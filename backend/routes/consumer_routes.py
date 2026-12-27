"""Consumer portal REST API routes covering all 15 consumer modules."""
import hashlib
import json
import secrets
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file
import io

from backend.config import Config
from backend.middleware.auth import get_client_ip, require_role
from backend.middleware.security import safe_upload_path, validate_upload_content
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import (
    AuditRepository,
    CaseRepository,
    EvidenceRepository,
    NotificationRepository,
)
from backend.services.extraction_service import compute_dhash, extract_evidence_record, transcribe_audio_file
from backend.services.knowledge_service import VERIFIED_AWARENESS_TOPICS, list_documents
from backend.services.language_service import detect_language, infer_food_category, translate_to_english
from backend.services.llm_service import get_ollama_health
from backend.services.parser_service import (
    evaluate_expiry_status,
    extract_expiry_fields,
    extract_invoice_fields,
)
from backend.services.report_service import generate_case_pdf_report, generate_cases_csv
from backend.services.risk_service import compute_deterministic_risk
from backend.services.summary_service import build_consumer_investigation_summary
from backend.services.worker_service import worker_instance
from backend.services.workflow_orchestrator import WorkflowOrchestrator

consumer_bp = Blueprint("consumer", __name__, url_prefix="/api/consumer")


def _owned_case(case_id: int):
    c = CaseRepository.get_by_id(case_id)
    if not c or (c["owner"] != g.current_user["id"] and g.current_user["role"] != "admin"):
        return None
    return c


@consumer_bp.get("/dashboard")
@require_role("user")
def dashboard():
    uid = g.current_user["id"]
    with get_connection() as conn:
        cases = [dict(r) for r in conn.execute("SELECT * FROM cases WHERE owner = ? ORDER BY id DESC", (uid,)).fetchall()]
        notifs = NotificationRepository.list_for_user(uid, limit=8)
        unread = NotificationRepository.unread_count(uid)

    total = len(cases)
    pending = sum(1 for c in cases if c["status"] in {"Submitted", "Evidence Processing", "Needs More Evidence"})
    investigating = sum(1 for c in cases if c["status"] in {"AI Investigation", "Human Review", "Under Review", "Resolution Proposed", "Investigated"})
    resolved = sum(1 for c in cases if c["status"] == "Resolved")
    escalated = sum(1 for c in cases if c["status"] == "Escalated")

    status_counts = {}
    for c in cases:
        status_counts[c["status"]] = status_counts.get(c["status"], 0) + 1

    return jsonify({
        "kpis": {
            "total": total,
            "pending": pending,
            "investigating": investigating,
            "resolved": resolved,
            "escalated": escalated,
        },
        "status_distribution": [{"name": k, "value": v} for k, v in status_counts.items()],
        "recent_cases": cases[:5],
        "notifications": notifs,
        "unread_notifications": unread,
        "ai_status": get_ollama_health(),
    })


@consumer_bp.get("/cases")
@require_role("user")
def list_my_cases():
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(50, max(1, int(request.args.get("per_page", 20))))
    items, total = CaseRepository.list_cases(
        owner=g.current_user["id"],
        status=request.args.get("status") or None,
        risk=request.args.get("risk") or None,
        category=request.args.get("category") or None,
        language=request.args.get("language") or None,
        search=request.args.get("search", ""),
        sort=request.args.get("sort", "newest"),
        page=page,
        per_page=per_page,
    )
    return jsonify({"items": items, "total": total, "page": page, "per_page": per_page})


@consumer_bp.post("/cases")
@require_role("user")
def create_case():
    # Accepts multipart/form-data (with files) or application/json
    if request.content_type and "multipart/form-data" in request.content_type:
        form = request.form
        files = request.files.getlist("evidence")
    else:
        form = request.get_json(silent=True) or {}
        files = []

    product = (form.get("product") or "").strip()
    description = (form.get("description") or "").strip()
    if not product:
        return jsonify({"error": "Product name is required."}), 400
    if not description and not files:
        return jsonify({"error": "Complaint description or voice/evidence attachment is required."}), 400
    if not description:
        description = "Voice / evidence complaint submitted for review."

    lang_hint = (form.get("language") or "auto").strip()
    lang_info = detect_language(description, preferred_hint=lang_hint)
    detected_lang = lang_info["language"]

    # Translate if non-English and Ollama is available (non-blocking fallback if offline)
    trans_res = translate_to_english(
        description,
        detected_lang,
        case_context={
            "product": product,
            "brand": (form.get("brand") or "").strip(),
            "seller_name": (form.get("seller_name") or "").strip(),
            "purchase_location": (form.get("purchase_location") or "").strip(),
            "purchase_date": (form.get("purchase_date") or "").strip(),
            "mfg_date": (form.get("mfg_date") or "").strip(),
            "expiry_date": (form.get("expiry_date") or "").strip(),
        },
    )

    # Validate files upfront before creating case
    validated_files = []
    for f in files:
        if not f or not f.filename:
            continue
        raw = f.read()
        try:
            clean_name, mime_type, ev_type = validate_upload_content(f.filename, raw)
            validated_files.append((clean_name, mime_type, ev_type, raw))
        except ValueError as exc:
            return jsonify({"error": f"{f.filename}: {exc}"}), 400

    raw_cat = (form.get("category") or "").strip()
    brand_val = (form.get("brand") or "").strip()
    resolved_category = (
        infer_food_category(product, brand_val, description)
        if not raw_cat or raw_cat.lower() == "auto"
        else raw_cat
    )

    cid = CaseRepository.create_case({
        "owner": g.current_user["id"],
        "product": product,
        "brand": brand_val,
        "category": resolved_category,
        "batch_number": (form.get("batch_number") or "").strip(),
        "purchase_date": (form.get("purchase_date") or "").strip(),
        "mfg_date": (form.get("mfg_date") or "").strip(),
        "expiry_date": (form.get("expiry_date") or "").strip(),
        "seller_name": (form.get("seller_name") or "").strip(),
        "purchase_location": (form.get("purchase_location") or "").strip(),
        "symptoms": (form.get("symptoms") or "").strip(),
        "description": description,
        "language": lang_hint,
        "detected_language": detected_lang,
        "translated_description": trans_res["translated_text"],
        "translation_status": trans_res["translation_status"],
        "idempotency_key": (form.get("idempotency_key") or "").strip() or None,
    })

    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    case_obj = CaseRepository.get_by_id(cid)
    for clean_name, mime_type, ev_type, raw in validated_files:
        ext = Path(clean_name).suffix.lower()
        stored_name = f"{secrets.token_hex(16)}{ext}"
        dest = safe_upload_path(stored_name)
        dest.write_bytes(raw)
        digest = hashlib.sha256(raw).hexdigest()
        dhash = compute_dhash(dest) if ev_type == "image" else ""
        EvidenceRepository.add_evidence(
            case_id=cid,
            name=clean_name,
            stored_path=stored_name,
            digest=digest,
            mime_type=mime_type,
            file_size=len(raw),
            evidence_type=ev_type,
            perceptual_hash=dhash,
        )

    NotificationRepository.notify(
        g.current_user["id"],
        f"Complaint {case_obj['tracking_id']} submitted",
        f"Your complaint for '{product}' has been recorded with {len(validated_files)} attachment(s).",
        category="complaint",
        case_id=cid,
    )
    AuditRepository.record(
        g.current_user["id"], "user", "complaint_created", "case", str(cid), {"product": product}, get_client_ip()
    )
    auto_job = WorkflowOrchestrator.handle_complaint_submitted(
        case_id=cid,
        owner=g.current_user["id"],
        tracking_id=case_obj["tracking_id"],
        evidence_count=len(validated_files),
        start_worker_cb=lambda: (worker_instance.start() if not current_app.config.get("TESTING") else None),
    )
    refreshed_case = CaseRepository.get_by_id(cid)
    return jsonify({
        "message": (
            "Complaint submitted and automated investigation started."
            if auto_job else "Complaint submitted successfully."
        ),
        "case": refreshed_case,
        "investigation_job": auto_job,
        "language": lang_info,
    }), 201


@consumer_bp.get("/cases/<int:cid>")
@require_role("user")
def get_case_detail(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    evidences = EvidenceRepository.list_for_case(cid)
    history = CaseRepository.get_status_history(cid)
    with get_connection() as conn:
        risk_row = conn.execute(
            "SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY id DESC LIMIT 1", (cid,)
        ).fetchone()
        resolutions = [
            dict(r) for r in conn.execute("SELECT * FROM resolutions WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()
        ]
        job = conn.execute("SELECT * FROM investigation_jobs WHERE case_id = ? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        fb = conn.execute("SELECT * FROM feedback WHERE case_id = ? AND user_id = ?", (cid, g.current_user["id"])).fetchone()
    return jsonify({
        "case": case,
        "evidence": evidences,
        "timeline": history,
        "risk_assessment": dict(risk_row) if risk_row else None,
        "resolutions": resolutions,
        "latest_job": dict(job) if job else None,
        "feedback": dict(fb) if fb else None,
        "investigation_summary": build_consumer_investigation_summary(cid, lang=request.args.get("lang", "en")),
    })


@consumer_bp.get("/cases/<int:cid>/investigation-summary")
@require_role("user")
def get_case_investigation_summary(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    lang = (request.args.get("lang") or "en").strip().lower()
    if lang not in {"en", "te", "hi"}:
        lang = "en"
    summary = build_consumer_investigation_summary(cid, lang=lang)
    return jsonify(summary)


@consumer_bp.post("/cases/<int:cid>/withdraw")
@require_role("user")
def withdraw_case(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    if case["status"] in {"Resolved", "Withdrawn"}:
        return jsonify({"error": f"Cannot withdraw a case already marked '{case['status']}'."}), 400
    remarks = (request.get_json(silent=True) or {}).get("reason", "Withdrawn by consumer.")
    CaseRepository.update_status(cid, "Withdrawn", changed_by=g.current_user["id"], remarks=remarks)
    NotificationRepository.notify(
        g.current_user["id"], f"{case['tracking_id']} withdrawn", "Your complaint was withdrawn.", "status", cid
    )
    return jsonify({"message": "Complaint withdrawn."})


@consumer_bp.post("/cases/<int:cid>/reopen")
@require_role("user")
def reopen_case(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    if case["status"] not in {"Resolved", "Withdrawn", "Needs More Evidence"}:
        return jsonify({"error": "Only resolved, withdrawn, or evidence-pending complaints can be reopened."}), 400
    remarks = (request.get_json(silent=True) or {}).get("reason", "Reopened by consumer for further review.")
    CaseRepository.update_status(cid, "Reopened", changed_by=g.current_user["id"], remarks=remarks)
    return jsonify({"message": "Complaint reopened for administrator review."})


@consumer_bp.post("/cases/<int:cid>/resolution-response")
@require_role("user")
def respond_to_resolution(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "").strip()
    notes = (data.get("notes") or "").strip()

    if action not in {"Accept Resolution", "Reject Resolution", "Request Re-investigation"}:
        return jsonify({"error": "Invalid resolution response action."}), 400
    if action in {"Reject Resolution", "Request Re-investigation"} and not notes:
        return jsonify({"error": "Please provide a reason or feedback for rejection / re-investigation."}), 400

    res = WorkflowOrchestrator.handle_consumer_resolution_response(
        case_id=cid,
        action=action,
        notes=notes,
        actor=g.current_user["id"],
        ip_address=get_client_ip(),
        start_worker_cb=lambda: (worker_instance.start() if not current_app.config.get("TESTING") else None),
    )
    return jsonify(res)


@consumer_bp.post("/voice/transcribe")
@require_role("user")
def voice_transcribe():
    audio_file = request.files.get("audio")
    if not audio_file or not audio_file.filename:
        return jsonify({"error": "Audio file is required."}), 400
    data = audio_file.read()
    try:
        clean_name, mime, ev_type = validate_upload_content(audio_file.filename, data)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if ev_type != "audio":
        return jsonify({"error": "Uploaded file is not a supported audio format."}), 400

    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    tmp_name = f"tmp_voice_{secrets.token_hex(12)}{Path(clean_name).suffix.lower()}"
    tmp_path = safe_upload_path(tmp_name)
    tmp_path.write_bytes(data)
    try:
        lang_hint = request.form.get("language", "auto")
        res = transcribe_audio_file(tmp_path, language_hint=lang_hint)
        transcript = res["text"]
        if not transcript:
            return jsonify({
                "transcription": "",
                "metadata": res["metadata"],
                "warning": "No speech could be detected in the audio recording. Never substituting fabricated text.",
            })
        detected = res["metadata"].get("detected_language", "en")
        lang_for_trans = lang_hint if lang_hint in {"en", "te", "hi"} else (detected if detected in {"te", "hi"} else detect_language(transcript)["language"])
        trans = translate_to_english(transcript, lang_for_trans)
        return jsonify({
            "transcription": transcript,
            "detected_language": lang_for_trans,
            "translation": trans,
            "metadata": res["metadata"],
        })
    except Exception as exc:
        return jsonify({"error": f"Speech recognition failed: {exc}"}), 500
    finally:
        if tmp_path.is_file():
            tmp_path.unlink(missing_ok=True)


@consumer_bp.post("/expiry/verify")
@require_role("user")
def verify_expiry():
    data = request.get_json(silent=True) or {}
    case_id = data.get("case_id")
    user_confirmed = (data.get("user_confirmed_date") or data.get("expiry_date") or "").strip()
    purchase_date = (data.get("purchase_date") or "").strip()

    extracted_candidates = []
    evidence_source = "manual_input"
    extracted_date_str = ""

    if case_id:
        case = _owned_case(int(case_id))
        if not case:
            return jsonify({"error": "Case not found."}), 404
        if not purchase_date:
            purchase_date = case.get("purchase_date") or ""
        evs = EvidenceRepository.list_for_case(case["id"])
        for ev in evs:
            if ev["evidence_type"] in {"image", "pdf"}:
                ext_res = extract_evidence_record(ev, case_context=case)
                fields = extract_expiry_fields(ext_res["text"])
                extracted_candidates.append({"evidence_id": ev["id"], "name": ev["name"], **fields})
                exp_obj = fields.get("expiry_date") or fields.get("use_by_date") or fields.get("best_before_date")
                if exp_obj and not extracted_date_str:
                    extracted_date_str = exp_obj.get("raw") or ""
                    evidence_source = ev["name"]

    evaluation = evaluate_expiry_status(
        extracted_date_str,
        user_confirmed_str=user_confirmed or None,
        purchase_str=purchase_date or None,
    )
    return jsonify({
        "evaluation": evaluation,
        "evidence_source": evidence_source,
        "extracted_candidates": extracted_candidates,
    })


@consumer_bp.post("/invoice/analyze")
@require_role("user")
def analyze_invoice():
    case_id = request.form.get("case_id") or (request.get_json(silent=True) or {}).get("case_id")
    if not case_id:
        return jsonify({"error": "Please select a complaint case."}), 400
    case = _owned_case(int(case_id))
    if not case:
        return jsonify({"error": "Case not found."}), 404

    evs = [e for e in EvidenceRepository.list_for_case(case["id"]) if e["evidence_type"] == "pdf"]
    if not evs:
        return jsonify({"results": [], "message": "No PDF invoice attachments found for this complaint."})

    results = []
    for ev in evs:
        ext_res = extract_evidence_record(ev, case_context=case)
        analysis = extract_invoice_fields(ext_res["text"], case_context=case)
        results.append({
            "evidence_id": ev["id"],
            "name": ev["name"],
            "extraction_status": ext_res["status"],
            "raw_text": ext_res["text"],
            "analysis": analysis,
        })
    return jsonify({"case": case, "results": results})


@consumer_bp.post("/image/analyze")
@require_role("user")
def analyze_food_image():
    data = request.get_json(silent=True) or {}
    case_id = data.get("case_id")
    if not case_id:
        return jsonify({"error": "Please select a complaint case."}), 400
    case = _owned_case(int(case_id))
    if not case:
        return jsonify({"error": "Case not found."}), 404

    evs = [e for e in EvidenceRepository.list_for_case(case["id"]) if e["evidence_type"] == "image"]
    if not evs:
        return jsonify({"results": [], "message": "No image attachments found for this complaint."})

    manual_indicators = data.get("visual_indicators") or {}
    results = []
    for ev in evs:
        ext_res = extract_evidence_record(ev, case_context=case)
        results.append({
            "evidence_id": ev["id"],
            "name": ev["name"],
            "ocr_capability": {
                "status": ext_res["status"],
                "extracted_text": ext_res["text"],
                "expiry_fields": ext_res["metadata"].get("expiry_fields"),
                "note": "OCR reads printed packaging text only; it never performs visual spoilage or pathogen detection.",
            },
            "visual_capability": {
                "vision_model_configured": bool(Config.OLLAMA_VISION_MODEL),
                "vision_model": Config.OLLAMA_VISION_MODEL or "None (Manual Visual Review Workflow active)",
                "manual_checklist_options": [
                    "Discoloration",
                    "Visible mold-like patterns",
                    "Damaged packaging",
                    "Leakage",
                    "Visible foreign objects",
                    "Unusual surface appearance",
                ],
                "reported_indicators": manual_indicators.get(str(ev["id"]), []),
                "limitations": (
                    "Ordinary photographs cannot detect bacteria, toxins, chemical contamination, or microscopic pathogens. "
                    "Images cannot establish that food is definitely safe or unsafe without qualified laboratory/human inspection."
                ),
            },
        })
    return jsonify({"case": case, "results": results})


@consumer_bp.post("/risk/assess")
@require_role("user")
def assess_risk():
    data = request.get_json(silent=True) or {}
    case_id = data.get("case_id")
    if case_id:
        case = _owned_case(int(case_id))
        if not case:
            return jsonify({"error": "Case not found."}), 404
        evs = EvidenceRepository.list_for_case(case["id"])
        exp_eval = evaluate_expiry_status(case.get("expiry_date") or "", purchase_str=case.get("purchase_date") or "")
        risk = compute_deterministic_risk(case, evs, expiry_eval=exp_eval)
        return jsonify({"case_id": case["id"], "risk": risk, "expiry": exp_eval})

    # Scenario assessment without mutating DB
    pseudo_case = {
        "description": data.get("description", ""),
        "symptoms": data.get("symptoms", ""),
        "category": data.get("category", "Other"),
        "purchase_date": data.get("purchase_date", ""),
        "expiry_date": data.get("expiry_date", ""),
    }
    exp_eval = evaluate_expiry_status(pseudo_case["expiry_date"], purchase_str=pseudo_case["purchase_date"]) if pseudo_case["expiry_date"] else None
    risk = compute_deterministic_risk(pseudo_case, [], expiry_eval=exp_eval)
    return jsonify({"risk": risk, "expiry": exp_eval})


@consumer_bp.get("/awareness")
@require_role("user")
def food_safety_awareness():
    docs = list_documents(status="Active")
    return jsonify({
        "verified_topics": VERIFIED_AWARENESS_TOPICS,
        "knowledge_articles": docs,
    })


@consumer_bp.get("/cases/<int:cid>/report.pdf")
@require_role("user")
def download_case_pdf(cid: int):
    case = _owned_case(cid)
    if not case:
        return jsonify({"error": "Case not found."}), 404
    evs = EvidenceRepository.list_for_case(cid)
    history = CaseRepository.get_status_history(cid)
    with get_connection() as conn:
        logs = [dict(r) for r in conn.execute("SELECT * FROM logs WHERE case_id = ? ORDER BY id ASC", (cid,)).fetchall()]
        risk_row = conn.execute("SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        resolutions = [dict(r) for r in conn.execute("SELECT * FROM resolutions WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()]
    pdf_bytes = generate_case_pdf_report(
        case, evs, logs, dict(risk_row) if risk_row else {}, resolutions, history, include_admin_internal=False
    )
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{case.get('tracking_id') or f'case_{cid}'}_report.pdf",
    )


@consumer_bp.get("/export.csv")
@require_role("user")
def export_my_csv():
    items, _ = CaseRepository.list_cases(owner=g.current_user["id"], page=1, per_page=500)
    csv_bytes = generate_cases_csv(items)
    return send_file(
        io.BytesIO(csv_bytes),
        mimetype="text/csv",
        as_attachment=True,
        download_name="foodguard_my_complaints.csv",
    )


@consumer_bp.get("/feedback")
@require_role("user")
def list_my_feedback():
    with get_connection() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT f.*, c.product, c.tracking_id, c.status
                FROM feedback f
                JOIN cases c ON c.id = f.case_id
                WHERE f.user_id = ?
                ORDER BY f.id DESC
                """,
                (g.current_user["id"],),
            ).fetchall()
        ]
    return jsonify({"items": rows})


@consumer_bp.post("/feedback")
@require_role("user")
def submit_feedback():
    data = request.get_json(silent=True) or {}
    case_id = int(data.get("case_id") or 0)
    rating = int(data.get("rating") or 0)
    satisfaction = (data.get("satisfaction") or "Satisfied").strip()
    comments = (data.get("comments") or "").strip()

    case = _owned_case(case_id)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    if rating < 1 or rating > 5:
        return jsonify({"error": "Rating must be between 1 and 5."}), 400
    if satisfaction not in {"Very Satisfied", "Satisfied", "Neutral", "Dissatisfied", "Very Dissatisfied"}:
        satisfaction = "Neutral"

    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id FROM feedback WHERE case_id = ? AND user_id = ?",
            (case_id, g.current_user["id"]),
        ).fetchone()
    if existing:
        return jsonify({"error": "Feedback has already been submitted for this complaint."}), 409

    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            "INSERT INTO feedback (case_id, user_id, rating, satisfaction, comments, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (case_id, g.current_user["id"], rating, satisfaction, comments, now),
        )
        conn.execute("UPDATE cases SET feedback = ?, updated_at = ? WHERE id = ?", (comments or satisfaction, now, case_id))
    return jsonify({"message": "Thank you! Your feedback has been recorded."}), 201


@consumer_bp.get("/notifications")
@require_role("user")
def get_notifications():
    uid = g.current_user["id"]
    return jsonify({
        "items": NotificationRepository.list_for_user(uid, limit=50),
        "unread": NotificationRepository.unread_count(uid),
    })


@consumer_bp.post("/notifications/read")
@require_role("user")
def mark_notifications_read():
    data = request.get_json(silent=True) or {}
    nid = data.get("notification_id")
    NotificationRepository.mark_read(g.current_user["id"], int(nid) if nid else None)
    return jsonify({"message": "Notifications marked as read.", "unread": NotificationRepository.unread_count(g.current_user["id"])})
