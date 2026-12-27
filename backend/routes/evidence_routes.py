"""Secure authenticated evidence upload, streaming preview/download, and SHA-256 verification routes."""
import hashlib
import secrets
from pathlib import Path

from flask import Blueprint, current_app, g, jsonify, request, send_file

from backend.config import Config
from backend.middleware.auth import get_client_ip, require_auth
from backend.middleware.security import safe_upload_path, validate_upload_content
from backend.models.database import transaction, utc_now_iso
from backend.models.repositories import AuditRepository, CaseRepository, EvidenceRepository, NotificationRepository
from backend.services.extraction_service import compute_dhash, compute_sha256, extract_evidence_record
from backend.services.worker_service import worker_instance
from backend.services.workflow_orchestrator import WorkflowOrchestrator

evidence_bp = Blueprint("evidence", __name__, url_prefix="/api/evidence")


def _can_access_case(case_id: int):
    case = CaseRepository.get_by_id(case_id)
    if not case:
        return None
    if g.current_user["role"] == "admin" or case["owner"] == g.current_user["id"]:
        return case
    return None


@evidence_bp.post("/cases/<int:case_id>/upload")
@require_auth
def upload_case_evidence(case_id: int):
    case = _can_access_case(case_id)
    if not case:
        return jsonify({"error": "Case not found or access denied."}), 404

    files = request.files.getlist("evidence")
    if not files:
        return jsonify({"error": "No evidence files provided."}), 400

    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    saved_items = []
    skipped_duplicates = []
    auto_extract = request.form.get("auto_extract", "true").lower() == "true"
    allow_duplicate = request.form.get("allow_duplicate", "false").lower() == "true"
    existing_digests = {
        e.get("digest"): e
        for e in EvidenceRepository.list_for_case(case_id)
        if e.get("digest") and e.get("verification_status") != "Withdrawn"
    }
    wrong_doc_warnings = []

    for f in files:
        if not f or not f.filename:
            continue
        data = f.read()
        try:
            clean_name, mime_type, ev_type = validate_upload_content(f.filename, data)
        except ValueError as exc:
            return jsonify({"error": f"{f.filename}: {exc}"}), 400

        digest = hashlib.sha256(data).hexdigest()
        if not allow_duplicate and digest in existing_digests:
            prev = existing_digests[digest]
            skipped_duplicates.append({
                "name": clean_name,
                "existing_name": prev.get("name"),
                "existing_id": prev.get("id"),
                "message": f"Skipped duplicate attachment '{clean_name}' — identical file already attached as '{prev.get('name')}'.",
            })
            continue

        ext = Path(clean_name).suffix.lower()
        stored_name = f"{secrets.token_hex(16)}{ext}"
        dest = safe_upload_path(stored_name)
        dest.write_bytes(data)

        dhash = compute_dhash(dest) if ev_type == "image" else ""
        eid = EvidenceRepository.add_evidence(
            case_id=case_id,
            name=clean_name,
            stored_path=stored_name,
            digest=digest,
            mime_type=mime_type,
            file_size=len(data),
            evidence_type=ev_type,
            perceptual_hash=dhash,
        )
        ev_row = EvidenceRepository.get_by_id(eid)
        existing_digests[digest] = ev_row
        extraction_res = None
        if auto_extract and ev_row:
            extraction_res = extract_evidence_record(ev_row, case_context=case)
            ev_row = EvidenceRepository.get_by_id(eid)
            doc_cls = (extraction_res.get("metadata") or {}).get("document_classification") or {}
            if doc_cls.get("doc_type") == "investigation_report":
                warn_msg = (
                    f"'{clean_name}' is a previous FoodGuard investigation report, not a purchase invoice or label. "
                    "Please withdraw or replace it with your purchase receipt."
                )
                wrong_doc_warnings.append(warn_msg)
                NotificationRepository.notify(
                    case["owner"],
                    f"Incorrect document type on {case['tracking_id']}",
                    warn_msg,
                    category="warning",
                    case_id=case_id,
                )

        saved_items.append({
            **ev_row,
            "extraction": extraction_res,
        })

    if not saved_items and skipped_duplicates:
        return jsonify({
            "error": skipped_duplicates[0]["message"],
            "skipped_duplicates": skipped_duplicates,
            "items": [],
        }), 409

    reinvestigation_job = None
    if saved_items:
        reinvestigation_job = WorkflowOrchestrator.handle_evidence_uploaded(
            case_id=case_id,
            actor=g.current_user["id"],
            actor_role=g.current_user["role"],
            saved_items=saved_items,
            skipped_duplicates=skipped_duplicates,
            auto_extract=auto_extract,
            start_worker_cb=lambda: (worker_instance.start() if not current_app.config.get("TESTING") else None),
        )

    AuditRepository.record(
        g.current_user["id"],
        g.current_user["role"],
        "evidence_uploaded",
        "case",
        str(case_id),
        {"count": len(saved_items)},
        get_client_ip(),
    )
    msg = f"{len(saved_items)} evidence file(s) uploaded and verified."
    if reinvestigation_job:
        msg += f" Fresh investigation job #{reinvestigation_job['id']} started automatically."
    if skipped_duplicates:
        msg += f" Skipped {len(skipped_duplicates)} duplicate attachment(s)."
    return jsonify({
        "message": msg,
        "items": saved_items,
        "skipped_duplicates": skipped_duplicates,
        "wrong_document_warnings": wrong_doc_warnings,
        "reinvestigation_job": reinvestigation_job,
    }), 201


@evidence_bp.get("/<int:eid>/content")
@require_auth
def get_evidence_content(eid: int):
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    case = _can_access_case(ev["case_id"])
    if not case:
        return jsonify({"error": "Unauthorized evidence access."}), 403

    try:
        file_path = safe_upload_path(ev["path"])
    except ValueError:
        return jsonify({"error": "Invalid evidence path."}), 400
    if not file_path.is_file():
        return jsonify({"error": "Evidence file is missing on server storage."}), 404

    actual_digest = compute_sha256(file_path)
    integrity_ok = actual_digest == ev.get("digest")
    download = request.args.get("download", "0") == "1"

    resp = send_file(
        file_path,
        mimetype=ev.get("mime_type") or "application/octet-stream",
        as_attachment=download,
        download_name=ev["name"],
    )
    resp.headers["X-FoodGuard-Integrity"] = "verified" if integrity_ok else "mismatch"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


@evidence_bp.get("/<int:eid>/verify-integrity")
@require_auth
def verify_evidence_integrity(eid: int):
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    if not _can_access_case(ev["case_id"]):
        return jsonify({"error": "Unauthorized."}), 403
    try:
        file_path = safe_upload_path(ev["path"])
    except ValueError:
        return jsonify({"error": "Invalid path."}), 400
    if not file_path.is_file():
        return jsonify({"integrity_verified": False, "error": "File missing from storage."}), 404

    actual_digest = compute_sha256(file_path)
    return jsonify({
        "evidence_id": eid,
        "stored_digest": ev["digest"],
        "actual_digest": actual_digest,
        "integrity_verified": actual_digest == ev["digest"],
        "authenticity_note": (
            "SHA-256 integrity confirms the file bytes have not changed since upload. "
            "It does NOT prove the photo or invoice is authentic or unedited prior to upload."
        ),
    })


@evidence_bp.delete("/<int:eid>")
@require_auth
def delete_evidence(eid: int):
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    case = _can_access_case(ev["case_id"])
    if not case:
        return jsonify({"error": "Unauthorized."}), 403
    if g.current_user["role"] != "admin" and case["status"] not in {"Submitted", "Needs More Evidence"}:
        return jsonify({"error": "Evidence cannot be deleted after investigation has started."}), 400

    with transaction() as conn:
        conn.execute("DELETE FROM evidence WHERE id = ?", (eid,))
    try:
        fp = safe_upload_path(ev["path"])
        if fp.is_file():
            fp.unlink()
    except Exception:
        pass
    AuditRepository.record(g.current_user["id"], g.current_user["role"], "evidence_deleted", "evidence", str(eid), ip_address=get_client_ip())
    return jsonify({"message": "Evidence removed."})


@evidence_bp.post("/<int:eid>/withdraw")
@require_auth
def withdraw_evidence(eid: int):
    """Mark incorrectly uploaded evidence as Withdrawn while preserving file & audit history."""
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    case = _can_access_case(ev["case_id"])
    if not case:
        return jsonify({"error": "Unauthorized."}), 403
    if g.current_user["role"] != "admin" and case["status"] == "Resolved":
        return jsonify({"error": "Cannot modify evidence on a resolved complaint."}), 400

    reason = ((request.get_json(silent=True) or {}).get("reason") or "Withdrawn as incorrect or unneeded attachment.").strip()
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            "UPDATE evidence SET verification_status = 'Withdrawn', verification_notes = ?, verified_by = ?, updated_at = ? WHERE id = ?",
            (reason, g.current_user["id"], now, eid),
        )
    AuditRepository.record(
        g.current_user["id"], g.current_user["role"], "evidence_withdrawn", "evidence", str(eid),
        {"case_id": ev["case_id"], "name": ev["name"], "reason": reason}, get_client_ip(),
    )
    return jsonify({"message": f"Evidence '{ev['name']}' withdrawn and preserved in audit history.", "evidence_id": eid})


@evidence_bp.post("/<int:eid>/replace")
@require_auth
def replace_evidence(eid: int):
    """Withdraw an incorrect evidence file cleanly with audit trail, upload replacement, and trigger reinvestigation."""
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    case = _can_access_case(ev["case_id"])
    if not case:
        return jsonify({"error": "Unauthorized."}), 403
    if g.current_user["role"] != "admin" and case["status"] == "Resolved":
        return jsonify({"error": "Cannot modify evidence on a resolved complaint."}), 400

    f = request.files.get("evidence")
    if not f or not f.filename:
        return jsonify({"error": "Please select a replacement file."}), 400
    data = f.read()
    try:
        clean_name, mime_type, ev_type = validate_upload_content(f.filename, data)
    except ValueError as exc:
        return jsonify({"error": f"{f.filename}: {exc}"}), 400

    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(data).hexdigest()
    ext = Path(clean_name).suffix.lower()
    stored_name = f"{secrets.token_hex(16)}{ext}"
    dest = safe_upload_path(stored_name)
    dest.write_bytes(data)
    dhash = compute_dhash(dest) if ev_type == "image" else ""

    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            "UPDATE evidence SET verification_status = 'Withdrawn', verification_notes = ?, verified_by = ?, updated_at = ? WHERE id = ?",
            (f"Replaced with '{clean_name}'", g.current_user["id"], now, eid),
        )

    new_eid = EvidenceRepository.add_evidence(
        case_id=ev["case_id"],
        name=clean_name,
        stored_path=stored_name,
        digest=digest,
        mime_type=mime_type,
        file_size=len(data),
        evidence_type=ev_type,
        perceptual_hash=dhash,
    )
    new_ev = EvidenceRepository.get_by_id(new_eid)
    extraction_res = extract_evidence_record(new_ev, case_context=case) if new_ev else None
    new_ev = EvidenceRepository.get_by_id(new_eid)

    AuditRepository.record(
        g.current_user["id"], g.current_user["role"], "evidence_replaced", "evidence", str(eid),
        {"case_id": ev["case_id"], "old_name": ev["name"], "new_id": new_eid, "new_name": clean_name}, get_client_ip(),
    )
    reinv_job = WorkflowOrchestrator.handle_evidence_uploaded(
        case_id=ev["case_id"],
        actor=g.current_user["id"],
        actor_role=g.current_user["role"],
        saved_items=[{**new_ev, "extraction": extraction_res}],
        skipped_duplicates=[],
        auto_extract=True,
        start_worker_cb=lambda: (worker_instance.start() if not current_app.config.get("TESTING") else None),
    )
    return jsonify({
        "message": f"Replaced '{ev['name']}' with '{clean_name}' and queued fresh verification.",
        "replaced_id": eid,
        "item": new_ev,
        "reinvestigation_job": reinv_job,
    }), 201
