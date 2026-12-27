"""Administrator portal REST API routes covering all 15 admin modules."""
import io
import json
import secrets
import time
from flask import Blueprint, Response, current_app, g, jsonify, request, send_file, stream_with_context
from werkzeug.security import generate_password_hash

from backend.middleware.auth import get_client_ip, require_role
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import (
    AuditRepository,
    CaseRepository,
    EvidenceRepository,
    JobRepository,
    NotificationRepository,
    PolicyRepository,
    UserRepository,
    WorkflowEventRepository,
)
from backend.services.duplicate_service import analyze_duplicates
from backend.services.extraction_service import extract_evidence_record
from backend.services.knowledge_service import (
    create_document,
    extract_text_from_knowledge_upload,
    list_documents,
    retrieve_relevant_chunks,
    update_document,
)
from backend.services.llm_service import get_ollama_health
from backend.services.parser_service import extract_invoice_fields
from backend.services.report_service import generate_case_pdf_report, generate_cases_csv
from backend.services.summary_service import build_admin_final_summary
from backend.services.worker_service import worker_instance

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/dashboard")
@require_role("admin")
def admin_dashboard():
    with get_connection() as conn:
        total_consumers = int(conn.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'user'").fetchone()["c"])
        pending_activations = int(conn.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'user' AND status = 'Pending'").fetchone()["c"])
        cases = [dict(r) for r in conn.execute("SELECT * FROM cases ORDER BY id DESC").fetchall()]
        jobs = [dict(r) for r in conn.execute("SELECT * FROM investigation_jobs ORDER BY id DESC").fetchall()]
        recent_audit = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 10").fetchall()]
        avg_res_row = conn.execute(
            """
            SELECT AVG((julianday(updated_at) - julianday(created)) * 24.0) AS avg_hours
            FROM cases WHERE status = 'Resolved' AND updated_at IS NOT NULL AND created IS NOT NULL
            """
        ).fetchone()
        avg_proc_row = conn.execute(
            """
            SELECT AVG((julianday(completed_at) - julianday(started_at)) * 86400.0) AS avg_sec
            FROM investigation_jobs
            WHERE status = 'Completed' AND started_at IS NOT NULL AND started_at != ''
              AND completed_at IS NOT NULL AND completed_at != ''
            """
        ).fetchone()

    total_cases = len(cases)
    open_investigations = sum(1 for c in cases if c["status"] in {"Submitted", "Evidence Processing", "AI Investigation", "Human Review", "Under Review", "Investigated", "Reopened"})
    high_risk = sum(1 for c in cases if c["risk"] in {"High", "Critical"})
    resolved = sum(1 for c in cases if c["status"] == "Resolved")
    escalated = sum(1 for c in cases if c["status"] == "Escalated")
    avg_hours = round(float(avg_res_row["avg_hours"]), 1) if avg_res_row and avg_res_row["avg_hours"] is not None else None
    avg_proc_sec = round(float(avg_proc_row["avg_sec"]), 1) if avg_proc_row and avg_proc_row["avg_sec"] is not None else None

    # Autonomous operations telemetry
    investigated_case_ids = {int(j["case_id"]) for j in jobs if j.get("status") == "Completed"}
    auto_investigated = sum(1 for c in cases if c["id"] in investigated_case_ids or c.get("automated_flow"))
    auto_proposed = sum(1 for c in cases if (c.get("reviewer_id") or "").startswith("system:") and c.get("resolution_decision"))
    auto_closed = sum(1 for c in cases if c.get("status") == "Resolved" and c.get("auto_decision_code") == "INTERNAL_REVIEW_CLOSED")
    pending_evidence = sum(1 for c in cases if c.get("status") == "Needs More Evidence")
    human_intervention_queue = [
        c for c in cases
        if c.get("status") in {"Human Review", "Escalated", "Investigation Failed"} or c.get("human_intervention_required")
    ]
    failed_jobs = sum(1 for j in jobs if j.get("status") == "Failed")
    total_jobs = len(jobs)
    completed_jobs = sum(1 for j in jobs if j.get("status") == "Completed")
    automation_success_rate = round((completed_jobs / total_jobs) * 100, 1) if total_jobs else 100.0
    manual_intervention_rate = round((len(human_intervention_queue) / total_cases) * 100, 1) if total_cases else 0.0

    policies = PolicyRepository.get_all()
    workflow_events = WorkflowEventRepository.list_recent(limit=25)

    status_dist = {}
    risk_dist = {}
    monthly = {}
    for c in cases:
        status_dist[c["status"]] = status_dist.get(c["status"], 0) + 1
        risk_dist[c["risk"]] = risk_dist.get(c["risk"], 0) + 1
        month_key = (c.get("created") or "")[:7] or "Unknown"
        monthly[month_key] = monthly.get(month_key, 0) + 1

    return jsonify({
        "kpis": {
            "total_consumers": total_consumers,
            "pending_activations": pending_activations,
            "total_complaints": total_cases,
            "open_investigations": open_investigations,
            "high_risk_complaints": high_risk,
            "resolved_complaints": resolved,
            "escalated_complaints": escalated,
            "avg_resolution_hours": avg_hours,
            "automatically_investigated": auto_investigated,
            "auto_proposed_resolutions": auto_proposed,
            "auto_closed_reviews": auto_closed,
            "pending_consumer_evidence": pending_evidence,
            "human_intervention_count": len(human_intervention_queue),
            "failed_investigations": failed_jobs,
            "automation_success_rate_pct": automation_success_rate,
            "avg_processing_seconds": avg_proc_sec,
            "manual_intervention_rate_pct": manual_intervention_rate,
        },
        "automation": {
            "enabled": bool(policies.get("automation_enabled", True)),
            "policies": policies,
            "recent_events": workflow_events,
            "human_intervention_queue": human_intervention_queue[:12],
        },
        "status_distribution": [{"name": k, "value": v} for k, v in status_dist.items()],
        "risk_distribution": [{"name": k, "value": v} for k, v in risk_dist.items()],
        "monthly_trends": [{"month": k, "count": v} for k, v in sorted(monthly.items())],
        "recent_cases": cases[:6],
        "recent_activity": recent_audit,
        "ai_status": get_ollama_health(),
        "worker": worker_instance.status(),
    })


@admin_bp.get("/users")
@require_role("admin")
def list_users():
    status = request.args.get("status") or None
    role = request.args.get("role") or None
    search = request.args.get("search", "")
    users = UserRepository.list_users(status=status, role=role, search=search)
    audits = AuditRepository.list_recent(limit=40)
    return jsonify({"items": users, "audit_history": [a for a in audits if a["target_type"] == "user"][:20]})


@admin_bp.get("/users/<uid>/history")
@require_role("admin")
def user_detail_history(uid: str):
    user = UserRepository.get_by_id(uid)
    if not user:
        return jsonify({"error": "User not found."}), 404
    cases, total = CaseRepository.list_cases(owner=uid, page=1, per_page=100)
    safe_user = {k: v for k, v in user.items() if k != "password"}
    return jsonify({"user": safe_user, "cases": cases, "total_cases": total})


@admin_bp.post("/users/<uid>/status")
@require_role("admin")
def update_user_status(uid: str):
    if uid == g.current_user["id"]:
        return jsonify({"error": "You cannot modify your own administrator account status."}), 400
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    reason = (data.get("reason") or "").strip()
    if new_status not in {"Active", "Pending", "Rejected", "Suspended"}:
        return jsonify({"error": "Invalid user status."}), 400

    ok = UserRepository.update_status(uid, new_status, reason=reason)
    if not ok:
        return jsonify({"error": "User not found."}), 404

    NotificationRepository.notify(
        uid,
        f"Account status updated: {new_status}",
        f"An administrator set your account status to {new_status}." + (f" Note: {reason}" if reason else ""),
        category="account",
    )
    AuditRepository.record(
        g.current_user["id"],
        "admin",
        f"user_status_{new_status.lower()}",
        "user",
        uid,
        {"status": new_status, "reason": reason},
        get_client_ip(),
    )
    return jsonify({"message": f"Account '{uid}' updated to {new_status}."})


@admin_bp.post("/users/<uid>/reset-password")
@require_role("admin")
def admin_reset_user_password(uid: str):
    user = UserRepository.get_by_id(uid)
    if not user:
        return jsonify({"error": "User not found."}), 404
    data = request.get_json(silent=True) or {}
    temp_pw = (data.get("new_password") or "").strip() or f"FG-{secrets.token_urlsafe(8)}"
    if len(temp_pw) < 8:
        return jsonify({"error": "Reset password must be at least 8 characters."}), 400

    UserRepository.update_password(uid, generate_password_hash(temp_pw), must_change=1)
    AuditRepository.record(
        g.current_user["id"], "admin", "admin_password_reset", "user", uid, ip_address=get_client_ip()
    )
    NotificationRepository.notify(
        uid,
        "Password reset by administrator",
        "An administrator issued a temporary password reset. Please change your password after signing in.",
        category="security",
    )
    return jsonify({
        "message": "Password reset successfully. User will be prompted to change password after login.",
        "temporary_password": temp_pw,
    })


@admin_bp.get("/cases")
@require_role("admin")
def list_all_cases():
    page = max(1, int(request.args.get("page", 1)))
    per_page = min(100, max(1, int(request.args.get("per_page", 20))))
    items, total = CaseRepository.list_cases(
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


@admin_bp.patch("/cases/<int:cid>")
@require_role("admin")
def update_case_metadata(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    data = request.get_json(silent=True) or {}
    new_status = data.get("status") or case["status"]
    priority = data.get("priority") or case.get("priority", "Normal")
    assigned_to = data.get("assigned_to") if "assigned_to" in data else case.get("assigned_to", "")
    remarks = (data.get("remarks") or "Updated by administrator.").strip()

    allowed_statuses = {
        "Submitted", "Evidence Processing", "AI Investigation", "Human Review",
        "Under Review", "Resolution Proposed", "Resolved", "Needs More Evidence",
        "Escalated", "Reopened", "Withdrawn", "Investigation Failed",
    }
    if new_status not in allowed_statuses:
        return jsonify({"error": "Invalid case status."}), 400
    if priority not in {"Low", "Normal", "High", "Urgent"}:
        return jsonify({"error": "Invalid priority level."}), 400

    CaseRepository.update_status(
        cid, new_status, changed_by=g.current_user["id"], remarks=remarks, priority=priority, assigned_to=assigned_to
    )
    if new_status != case["status"]:
        NotificationRepository.notify(
            case["owner"],
            f"Status update for {case['tracking_id']}",
            f"Your complaint moved from '{case['status']}' to '{new_status}'. {remarks}",
            category="status",
            case_id=cid,
        )
    AuditRepository.record(
        g.current_user["id"], "admin", "case_updated", "case", str(cid),
        {"status": new_status, "priority": priority, "assigned_to": assigned_to}, get_client_ip()
    )
    return jsonify({"message": "Complaint updated.", "case": CaseRepository.get_by_id(cid)})


@admin_bp.post("/cases/<int:cid>/investigate")
@require_role("admin")
def enqueue_investigation(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    if not current_app.config.get("TESTING"):
        worker_instance.start()
    job_id, created = JobRepository.enqueue_investigation(cid, g.current_user["id"])
    if not created:
        return jsonify({
            "message": "An investigation job is already queued or running for this case.",
            "job": JobRepository.get_job(job_id),
        }), 200
    CaseRepository.update_status(
        cid, "Evidence Processing", changed_by=g.current_user["id"], remarks=f"Queued investigation job #{job_id}"
    )
    AuditRepository.record(
        g.current_user["id"], "admin", "investigation_queued", "case", str(cid), {"job_id": job_id}, get_client_ip()
    )
    return jsonify({"message": f"Investigation job #{job_id} queued.", "job": JobRepository.get_job(job_id)}), 202


@admin_bp.get("/jobs/<int:job_id>")
@require_role("admin")
def get_job_status(job_id: int):
    job = JobRepository.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found."}), 404
    return jsonify({"job": job})


@admin_bp.get("/jobs/<int:job_id>/stream")
@require_role("admin")
def stream_job_progress(job_id: int):
    def event_stream():
        for _ in range(120):
            job = JobRepository.get_job(job_id)
            if not job:
                yield f"data: {json.dumps({'error': 'Job not found'})}\n\n"
                break
            yield f"data: {json.dumps(job)}\n\n"
            if job["status"] in {"Completed", "Failed", "Cancelled"}:
                break
            time.sleep(1.0)
    return Response(stream_with_context(event_stream()), mimetype="text/event-stream")


@admin_bp.post("/jobs/<int:job_id>/cancel")
@require_role("admin")
def cancel_job(job_id: int):
    with transaction() as conn:
        cur = conn.execute(
            "UPDATE investigation_jobs SET cancel_requested = 1, updated_at = ? WHERE id = ? AND status IN ('Queued', 'Running')",
            (utc_now_iso(), job_id),
        )
        if cur.rowcount == 0:
            return jsonify({"error": "Job is not active or does not exist."}), 400
    return jsonify({"message": "Cancellation requested for job."})


@admin_bp.post("/jobs/<int:job_id>/retry")
@require_role("admin")
def retry_job(job_id: int):
    job = JobRepository.get_job(job_id)
    if not job:
        return jsonify({"error": "Job not found."}), 404
    if not current_app.config.get("TESTING"):
        worker_instance.start()
    new_job_id, created = JobRepository.enqueue_investigation(job["case_id"], g.current_user["id"])
    return jsonify({"message": "Retry job queued." if created else "Active job already exists.", "job": JobRepository.get_job(new_job_id)})


@admin_bp.get("/cases/<int:cid>/investigation")
@require_role("admin")
def get_investigation_workspace(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Case not found."}), 404
    evidences = EvidenceRepository.list_for_case(cid)
    history = CaseRepository.get_status_history(cid)
    with get_connection() as conn:
        all_logs = [dict(r) for r in conn.execute("SELECT * FROM logs WHERE case_id = ? ORDER BY id ASC", (cid,)).fetchall()]
        jobs = [dict(r) for r in conn.execute("SELECT * FROM investigation_jobs WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()]
        risk_row = conn.execute("SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        resolutions = [dict(r) for r in conn.execute("SELECT * FROM resolutions WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()]
        escalations = [dict(r) for r in conn.execute("SELECT * FROM case_escalations WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()]
    latest_job = JobRepository.get_latest_for_case(cid)
    duplicates = analyze_duplicates(target_case_id=cid)

    for lg in all_logs:
        try:
            lg["structured"] = json.loads(lg.get("structured_output_json") or "{}")
        except Exception:
            lg["structured"] = {}
    for ev in evidences:
        try:
            ev["metadata"] = json.loads(ev.get("extracted_metadata_json") or "{}")
        except Exception:
            ev["metadata"] = {}
        try:
            ev["human_corrected_fields"] = json.loads(ev.get("human_corrected_fields_json") or "{}")
        except Exception:
            ev["human_corrected_fields"] = {}

    # Group logs by job_id (newest run first)
    logs_by_job: dict = {}
    for lg in all_logs:
        jid = lg.get("job_id")
        logs_by_job.setdefault(jid, []).append(lg)

    job_meta = {j["id"]: j for j in jobs}
    ordered_job_ids = [j["id"] for j in jobs if j["id"] in logs_by_job]
    for jid in sorted([k for k in logs_by_job.keys() if k not in job_meta], key=lambda x: x or 0, reverse=True):
        ordered_job_ids.append(jid)

    investigation_runs = []
    for jid in ordered_job_ids:
        jm = job_meta.get(jid) or {}
        run_logs = list(reversed(logs_by_job[jid]))
        investigation_runs.append({
            "job_id": jid,
            "status": jm.get("status") or ("Completed" if len(logs_by_job[jid]) >= 11 else "Legacy"),
            "started_at": jm.get("started_at") or jm.get("created_at") or (logs_by_job[jid][0].get("created") if logs_by_job[jid] else ""),
            "completed_at": jm.get("completed_at") or "",
            "stage_count": len(logs_by_job[jid]),
            "logs": run_logs,
        })

    req_job_id = request.args.get("job_id")
    selected_run = None
    if req_job_id is not None and str(req_job_id).isdigit():
        selected_run = next((r for r in investigation_runs if r["job_id"] == int(req_job_id)), None)
    if not selected_run and investigation_runs:
        selected_run = next((r for r in investigation_runs if r["status"] == "Completed"), investigation_runs[0])

    selected_logs = selected_run["logs"] if selected_run else []

    return jsonify({
        "case": case,
        "evidence": evidences,
        "agent_logs": selected_logs,
        "selected_job_id": selected_run["job_id"] if selected_run else None,
        "investigation_runs": [
            {k: v for k, v in r.items() if k != "logs"} for r in investigation_runs
        ],
        "latest_job": latest_job,
        "risk_assessment": dict(risk_row) if risk_row else None,
        "duplicates": duplicates,
        "resolutions": resolutions,
        "escalations": escalations,
        "timeline": history,
        "final_summary": build_admin_final_summary(cid),
    })


@admin_bp.post("/cases/<int:cid>/translation")
@require_role("admin")
def correct_case_translation(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Case not found."}), 404
    data = request.get_json(silent=True) or {}
    human_trans = (data.get("human_translated_description") or "").strip()
    notes = (data.get("notes") or "").strip()
    if not human_trans:
        return jsonify({"error": "Human-reviewed English translation is required."}), 400
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            """
            UPDATE cases
            SET human_translated_description = ?, translation_status = 'human_reviewed',
                translation_reviewed_by = ?, translation_reviewed_at = ?,
                translation_review_notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (human_trans, g.current_user["id"], now, notes, now, cid),
        )
    AuditRepository.record(
        g.current_user["id"], "admin", "translation_corrected", "case", str(cid),
        {"notes": notes}, get_client_ip(),
    )
    return jsonify({"message": "Human-reviewed translation saved.", "translation_status": "human_reviewed"})


@admin_bp.post("/evidence/<int:eid>/correct")
@require_role("admin")
def correct_evidence_fields(eid: int):
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    data = request.get_json(silent=True) or {}
    allowed_keys = ("product_name", "brand", "batch_number", "expiry_date", "purchase_date", "seller_name", "invoice_number", "notes")
    corrected = {k: str(data[k]).strip() for k in allowed_keys if k in data and str(data[k]).strip()}
    if not corrected:
        return jsonify({"error": "Provide at least one corrected field."}), 400
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            """
            UPDATE evidence
            SET human_corrected_fields_json = ?, corrected_by = ?, corrected_at = ?,
                verification_status = 'Human Reviewed'
            WHERE id = ?
            """,
            (json.dumps(corrected, ensure_ascii=False), g.current_user["id"], now, eid),
        )
    AuditRepository.record(
        g.current_user["id"], "admin", "evidence_fields_corrected", "evidence", str(eid),
        {"fields": list(corrected.keys()), "case_id": ev["case_id"]}, get_client_ip(),
    )
    return jsonify({"message": "Evidence field corrections saved with audit trail.", "corrected_fields": corrected})


@admin_bp.get("/evidence")
@require_role("admin")
def list_all_evidence():
    items = EvidenceRepository.list_all()
    for ev in items:
        try:
            ev["metadata"] = json.loads(ev.get("extracted_metadata_json") or "{}")
        except Exception:
            ev["metadata"] = {}
    return jsonify({"items": items})


@admin_bp.post("/evidence/<int:eid>/extract")
@require_role("admin")
def rerun_evidence_extraction(eid: int):
    ev = EvidenceRepository.get_by_id(eid)
    if not ev:
        return jsonify({"error": "Evidence not found."}), 404
    case = CaseRepository.get_by_id(ev["case_id"])
    res = extract_evidence_record(ev, case_context=case, force_refresh=True)
    return jsonify({"message": "Extraction completed.", "result": res, "evidence": EvidenceRepository.get_by_id(eid)})


@admin_bp.post("/evidence/<int:eid>/verify")
@require_role("admin")
def verify_evidence_item(eid: int):
    data = request.get_json(silent=True) or {}
    v_status = (data.get("verification_status") or "").strip()
    notes = (data.get("notes") or "").strip()
    allowed = {"Pending Review", "Relevant", "Partially Relevant", "Inconsistent", "Requires Manual Review", "Human Reviewed"}
    if v_status not in allowed:
        return jsonify({"error": "Invalid verification status."}), 400
    ok = EvidenceRepository.update_verification(eid, v_status, g.current_user["id"], notes)
    if not ok:
        return jsonify({"error": "Evidence not found."}), 404
    AuditRepository.record(
        g.current_user["id"], "admin", "evidence_verified", "evidence", str(eid),
        {"verification_status": v_status, "notes": notes}, get_client_ip()
    )
    return jsonify({"message": "Evidence verification saved.", "evidence": EvidenceRepository.get_by_id(eid)})


@admin_bp.get("/risk-monitoring")
@require_role("admin")
def risk_monitoring():
    with get_connection() as conn:
        cases = [dict(r) for r in conn.execute("SELECT * FROM cases ORDER BY risk_score DESC, id DESC").fetchall()]
        assessments = {
            r["case_id"]: dict(r)
            for r in conn.execute(
                """
                SELECT ra.* FROM risk_assessments ra
                INNER JOIN (SELECT case_id, MAX(id) AS max_id FROM risk_assessments GROUP BY case_id) latest
                ON ra.id = latest.max_id
                """
            ).fetchall()
        }
    for c in cases:
        ra = assessments.get(c["id"])
        if ra:
            ra["factors"] = json.loads(ra.get("factors_json") or "[]")
            ra["missing_info"] = json.loads(ra.get("missing_info_json") or "[]")
        c["risk_detail"] = ra

    dist = {}
    for c in cases:
        dist[c["risk"]] = dist.get(c["risk"], 0) + 1
    urgent = [c for c in cases if c["risk"] in {"High", "Critical"} or (c.get("risk_detail") or {}).get("requires_urgent_review")]
    return jsonify({"cases": cases, "urgent_queue": urgent, "distribution": dist})


@admin_bp.get("/duplicates")
@require_role("admin")
def duplicate_detection():
    text_thresh = request.args.get("text_threshold")
    img_dist = request.args.get("image_distance")
    report = analyze_duplicates(
        text_threshold=float(text_thresh) if text_thresh else None,
        image_distance=int(img_dist) if img_dist else None,
    )
    return jsonify(report)


@admin_bp.get("/knowledge")
@require_role("admin")
def get_knowledge_docs():
    status = request.args.get("status") or None
    search = request.args.get("search", "")
    return jsonify({"items": list_documents(status=status, search=search)})


@admin_bp.post("/knowledge")
@require_role("admin")
def add_knowledge_doc():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "Food Safety Guidance").strip()
    body = (data.get("body") or "").strip()
    source = (data.get("source") or "Administrator Entry").strip()
    category = (data.get("category") or "General").strip()
    if not body or len(body) < 10:
        return jsonify({"error": "Document content must be at least 10 characters."}), 400
    doc_id = create_document(title, body, source, category, g.current_user["id"])
    AuditRepository.record(g.current_user["id"], "admin", "knowledge_created", "knowledge", str(doc_id), {"title": title}, get_client_ip())
    return jsonify({"message": "Knowledge document added and indexed.", "id": doc_id}), 201


@admin_bp.post("/knowledge/upload")
@require_role("admin")
def upload_knowledge_doc():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "TXT or PDF file is required."}), 400
    title = (request.form.get("title") or f.filename).strip()
    source = (request.form.get("source") or "Uploaded Document").strip()
    category = (request.form.get("category") or "Uploaded Policy").strip()
    try:
        text = extract_text_from_knowledge_upload(f.filename, f.read())
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400
    if not text:
        return jsonify({"error": "No readable text found in uploaded document."}), 400
    doc_id = create_document(title, text[:30000], source, category, g.current_user["id"])
    return jsonify({"message": "Document ingested and chunked for RAG.", "id": doc_id}), 201


@admin_bp.patch("/knowledge/<int:doc_id>")
@require_role("admin")
def edit_knowledge_doc(doc_id: int):
    data = request.get_json(silent=True) or {}
    ok = update_document(
        doc_id,
        title=data.get("title"),
        body=data.get("body"),
        source=data.get("source"),
        category=data.get("category"),
        status=data.get("status"),
        actor_id=g.current_user["id"],
    )
    if not ok:
        return jsonify({"error": "Knowledge document not found."}), 404
    return jsonify({"message": "Knowledge document updated."})


@admin_bp.post("/knowledge/search")
@require_role("admin")
def search_knowledge():
    query = (request.get_json(silent=True) or {}).get("query", "")
    return jsonify({"chunks": retrieve_relevant_chunks(query, top_k=5)})


@admin_bp.post("/cases/<int:cid>/resolution")
@require_role("admin")
def record_resolution_decision(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Case not found."}), 404
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").strip()
    reason = (data.get("reason") or "").strip()
    refund_rec = bool(data.get("refund_recommended"))
    replace_rec = bool(data.get("replacement_recommended"))

    decision_to_status = {
        "Request Additional Evidence": "Needs More Evidence",
        "Approve Resolution Recommendation": "Resolution Proposed",
        "Reject Recommendation": "Under Review",
        "Recommend Refund Review": "Resolution Proposed",
        "Recommend Replacement Review": "Resolution Proposed",
        "Escalate Case": "Escalated",
        "Close Complaint": "Resolved",
        "Reopen Complaint": "Reopened",
    }
    if decision not in decision_to_status:
        return jsonify({"error": "Invalid resolution decision."}), 400
    if not reason:
        return jsonify({"error": "Reviewer reason/remarks are required for audit accountability."}), 400

    next_status = decision_to_status[decision]
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO resolutions (case_id, decision, reviewer_id, reason, refund_recommended, replacement_recommended, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (cid, decision, g.current_user["id"], reason, 1 if refund_rec else 0, 1 if replace_rec else 0, now),
        )
        conn.execute(
            """
            UPDATE cases
            SET resolution_decision = ?, reviewer_id = ?, reviewer_notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (decision, g.current_user["id"], reason, now, cid),
        )
    CaseRepository.update_status(cid, next_status, changed_by=g.current_user["id"], remarks=f"{decision}: {reason}")
    notif_titles = {
        "Needs More Evidence": f"Additional evidence requested for {case['tracking_id']}",
        "Resolution Proposed": f"Resolution proposed for {case['tracking_id']}",
        "Resolved": f"Complaint {case['tracking_id']} resolved",
        "Escalated": f"Complaint {case['tracking_id']} escalated",
    }
    NotificationRepository.notify(
        case["owner"],
        notif_titles.get(next_status, f"Reviewer decision on {case['tracking_id']}"),
        f"{decision} — {reason}",
        category="resolution" if next_status != "Escalated" else "escalation",
        case_id=cid,
    )
    AuditRepository.record(
        g.current_user["id"], "admin", "resolution_recorded", "case", str(cid),
        {"decision": decision, "next_status": next_status}, get_client_ip()
    )
    return jsonify({"message": f"Decision '{decision}' recorded.", "status": next_status})


@admin_bp.get("/escalations")
@require_role("admin")
def list_escalations():
    with get_connection() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT e.*, c.product, c.tracking_id, c.status AS case_status, c.risk, c.owner
                FROM case_escalations e
                JOIN cases c ON c.id = e.case_id
                ORDER BY e.id DESC
                """
            ).fetchall()
        ]
    return jsonify({"items": rows})


@admin_bp.post("/escalations")
@require_role("admin")
def create_escalation():
    data = request.get_json(silent=True) or {}
    cid = int(data.get("case_id") or 0)
    reason = (data.get("reason") or "").strip()
    priority = (data.get("priority") or "High").strip()
    reviewer = (data.get("responsible_reviewer") or g.current_user["id"]).strip()
    deadline = (data.get("deadline") or "").strip()

    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Complaint not found."}), 404
    if not reason:
        return jsonify({"error": "Escalation reason is required."}), 400
    if priority not in {"Normal", "High", "Urgent"}:
        priority = "High"

    now = utc_now_iso()
    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO case_escalations (case_id, reason, priority, responsible_reviewer, deadline, follow_up_status, escalated_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'Open', ?, ?, ?)
            """,
            (cid, reason, priority, reviewer, deadline, g.current_user["id"], now, now),
        )
        esc_id = int(cur.lastrowid)
    CaseRepository.update_status(cid, "Escalated", changed_by=g.current_user["id"], remarks=f"Escalated ({priority}): {reason}", priority=priority)
    NotificationRepository.notify(
        case["owner"],
        f"Case {case['tracking_id']} escalated for priority review",
        f"Escalated internally ({priority}): {reason}. Note: external authority submission is manual unless configured.",
        category="escalation",
        case_id=cid,
    )
    AuditRepository.record(g.current_user["id"], "admin", "case_escalated", "case", str(cid), {"esc_id": esc_id, "priority": priority}, get_client_ip())
    return jsonify({"message": "Case escalated for priority human follow-up.", "id": esc_id}), 201


@admin_bp.patch("/escalations/<int:esc_id>")
@require_role("admin")
def update_escalation(esc_id: int):
    data = request.get_json(silent=True) or {}
    follow_up = (data.get("follow_up_status") or "").strip()
    if follow_up not in {"Open", "In Progress", "Awaiting External Response", "Closed"}:
        return jsonify({"error": "Invalid follow-up status."}), 400
    with transaction() as conn:
        cur = conn.execute(
            "UPDATE case_escalations SET follow_up_status = ?, updated_at = ? WHERE id = ?",
            (follow_up, utc_now_iso(), esc_id),
        )
        if cur.rowcount == 0:
            return jsonify({"error": "Escalation record not found."}), 404
    return jsonify({"message": "Escalation status updated."})


@admin_bp.get("/analytics")
@require_role("admin")
def analytics():
    with get_connection() as conn:
        cases = [dict(r) for r in conn.execute("SELECT * FROM cases").fetchall()]
        evidences = [dict(r) for r in conn.execute("SELECT evidence_type FROM evidence").fetchall()]
        feedbacks = [dict(r) for r in conn.execute("SELECT rating, satisfaction FROM feedback").fetchall()]
        logs = [dict(r) for r in conn.execute("SELECT agent, status, duration_ms FROM logs").fetchall()]

    def _agg(items, key, default="Unknown"):
        counts = {}
        for x in items:
            v = x.get(key) or default
            counts[v] = counts.get(v, 0) + 1
        return [{"name": k, "value": v} for k, v in counts.items()]

    monthly = {}
    for c in cases:
        m = (c.get("created") or "")[:7] or "Unknown"
        monthly[m] = monthly.get(m, 0) + 1

    resolved_count = sum(1 for c in cases if c["status"] == "Resolved")
    resolution_rate = round((resolved_count / len(cases)) * 100, 1) if cases else 0.0

    agent_perf = {}
    for l in logs:
        ag = l["agent"]
        bucket = agent_perf.setdefault(ag, {"agent": ag, "runs": 0, "total_ms": 0, "failures": 0})
        bucket["runs"] += 1
        bucket["total_ms"] += int(l.get("duration_ms") or 0)
        if l.get("status") == "Failed":
            bucket["failures"] += 1
    agent_perf_list = [
        {
            "agent": v["agent"],
            "runs": v["runs"],
            "avg_ms": round(v["total_ms"] / v["runs"], 1) if v["runs"] else 0,
            "failures": v["failures"],
        }
        for v in agent_perf.values()
    ]

    avg_rating = round(sum(f["rating"] for f in feedbacks) / len(feedbacks), 2) if feedbacks else None

    return jsonify({
        "by_category": _agg(cases, "category", "Other"),
        "by_language": _agg(cases, "detected_language", "en"),
        "by_risk": _agg(cases, "risk", "Unassessed"),
        "by_status": _agg(cases, "status", "Submitted"),
        "monthly_trends": [{"month": k, "count": v} for k, v in sorted(monthly.items())],
        "evidence_types": _agg(evidences, "evidence_type", "other"),
        "satisfaction": _agg(feedbacks, "satisfaction", "Neutral"),
        "avg_rating": avg_rating,
        "feedback_count": len(feedbacks),
        "resolution_rate_pct": resolution_rate,
        "agent_performance": agent_perf_list,
    })


@admin_bp.get("/export.csv")
@require_role("admin")
def export_admin_csv():
    status = request.args.get("status") or None
    date_from = request.args.get("date_from") or None
    date_to = request.args.get("date_to") or None
    clauses = ["1=1"]
    params = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if date_from:
        clauses.append("date(created) >= date(?)")
        params.append(date_from)
    if date_to:
        clauses.append("date(created) <= date(?)")
        params.append(date_to)
    with get_connection() as conn:
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM cases WHERE {' AND '.join(clauses)} ORDER BY id DESC", params).fetchall()]
    AuditRepository.record(g.current_user["id"], "admin", "csv_exported", "cases", f"count={len(rows)}", ip_address=get_client_ip())
    csv_bytes = generate_cases_csv(rows)
    return send_file(io.BytesIO(csv_bytes), mimetype="text/csv", as_attachment=True, download_name="foodguard_admin_export.csv")


@admin_bp.get("/cases/<int:cid>/report.pdf")
@require_role("admin")
def admin_case_pdf(cid: int):
    case = CaseRepository.get_by_id(cid)
    if not case:
        return jsonify({"error": "Case not found."}), 404
    evs = EvidenceRepository.list_for_case(cid)
    history = CaseRepository.get_status_history(cid)
    with get_connection() as conn:
        logs = [dict(r) for r in conn.execute("SELECT * FROM logs WHERE case_id = ? ORDER BY id ASC", (cid,)).fetchall()]
        risk_row = conn.execute("SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY id DESC LIMIT 1", (cid,)).fetchone()
        resolutions = [dict(r) for r in conn.execute("SELECT * FROM resolutions WHERE case_id = ? ORDER BY id DESC", (cid,)).fetchall()]
    pdf_bytes = generate_case_pdf_report(
        case, evs, logs, dict(risk_row) if risk_row else {}, resolutions, history, include_admin_internal=True
    )
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{case.get('tracking_id') or f'case_{cid}'}_resolution_report.pdf",
    )


@admin_bp.get("/agents/logs")
@require_role("admin")
def agent_monitoring():
    with get_connection() as conn:
        logs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT l.*, c.product, c.tracking_id
                FROM logs l
                LEFT JOIN cases c ON c.id = l.case_id
                ORDER BY l.id DESC LIMIT 150
                """
            ).fetchall()
        ]
    for lg in logs:
        try:
            lg["structured"] = json.loads(lg.get("structured_output_json") or "{}")
        except Exception:
            lg["structured"] = {}
    jobs = JobRepository.list_jobs(limit=50)
    return jsonify({"logs": logs, "jobs": jobs, "worker": worker_instance.status()})


@admin_bp.get("/automation/policies")
@require_role("admin")
def get_automation_policies():
    return jsonify({
        "policies": PolicyRepository.get_all(),
        "detailed": PolicyRepository.list_detailed(),
    })


@admin_bp.put("/automation/policies")
@require_role("admin")
def update_automation_policies():
    data = request.get_json(silent=True) or {}
    updates = data.get("policies") if isinstance(data.get("policies"), dict) else data
    if not isinstance(updates, dict) or not updates:
        return jsonify({"error": "No policy values provided."}), 400
    allowed = set(PolicyRepository.DEFAULTS.keys())
    applied = {}
    for k, v in updates.items():
        if k not in allowed:
            continue
        if k in {"max_auto_evidence_requests", "max_auto_reinvestigations", "escalation_risk_threshold", "escalate_on_failed_jobs"}:
            try:
                num = int(v)
                if num < 0 or num > 100:
                    return jsonify({"error": f"Invalid numeric threshold for {k}."}), 400
                v = num
            except (TypeError, ValueError):
                return jsonify({"error": f"Policy '{k}' must be an integer."}), 400
        PolicyRepository.set_policy(k, v, updated_by=g.current_user["id"])
        applied[k] = v
    AuditRepository.record(
        g.current_user["id"], "admin", "automation_policies_updated", "policy", "global", applied, get_client_ip()
    )
    return jsonify({"message": "Automation policies updated.", "policies": PolicyRepository.get_all()})


@admin_bp.post("/automation/toggle")
@require_role("admin")
def toggle_automation():
    data = request.get_json(silent=True) or {}
    current = PolicyRepository.get_all().get("automation_enabled", True)
    new_val = bool(data["enabled"]) if "enabled" in data else (not current)
    policies = PolicyRepository.set_policy("automation_enabled", new_val, updated_by=g.current_user["id"])
    AuditRepository.record(
        g.current_user["id"],
        "admin",
        "automation_resumed" if new_val else "automation_paused",
        "policy",
        "automation_enabled",
        {"enabled": new_val},
        get_client_ip(),
    )
    return jsonify({
        "message": f"Autonomous complaint automation {'resumed' if new_val else 'paused'}.",
        "enabled": new_val,
        "policies": policies,
    })


@admin_bp.get("/automation/events")
@require_role("admin")
def list_workflow_events():
    cid = request.args.get("case_id", type=int)
    limit = min(100, max(1, int(request.args.get("limit", 40))))
    return jsonify({"events": WorkflowEventRepository.list_recent(limit=limit, case_id=cid)})
