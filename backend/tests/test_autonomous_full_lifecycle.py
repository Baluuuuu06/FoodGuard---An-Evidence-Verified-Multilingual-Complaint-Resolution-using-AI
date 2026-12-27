"""Comprehensive Section 15 autonomous agentic complaint resolution & safety gate tests."""
import io
from pathlib import Path
from PIL import Image

from backend.models.database import get_connection, transaction
from backend.models.repositories import CaseRepository, JobRepository, PolicyRepository, WorkflowEventRepository
from backend.services.worker_service import worker_instance
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def _make_blank_png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_full_zero_admin_autonomous_routine_lifecycle(client_with_csrf, monkeypatch):
    """
    Section 15 Core Test: Zero-Admin Routine Lifecycle:
    Register -> Auto-Activate -> Submit with unreadable image -> Auto-Queue Investigation ->
    Auto-Request Additional Evidence -> Upload readable label + invoice -> Auto-Reinvestigate ->
    Auto-Propose Refund Review (with invoice amount) -> Consumer Accepts -> Auto-Close Internal Review -> Download PDF.
    """
    client, get_csrf, _app, _db, _up = client_with_csrf

    import backend.agents.orchestrator as orch
    monkeypatch.setattr(orch, "get_ollama_health", lambda force_refresh=False: {"ready": False, "ai_state": "offline"})
    monkeypatch.setattr("backend.services.language_service.get_ollama_health", lambda force_refresh=False: {"ready": False})

    # 1. Consumer registers -> automatic activation without admin login
    csrf = get_csrf()
    reg = client.post(
        "/api/auth/register",
        json={
            "uid": "auto_cons1",
            "name": "Autonomous Consumer",
            "email": "autocons1@example.com",
            "phone": "9876543210",
            "password": "UserPass!2026",
            "confirm": "UserPass!2026",
        },
        headers=auth_headers(csrf),
    )
    assert reg.status_code == 201
    assert reg.get_json()["status"] == "Active"
    assert reg.get_json()["auto_activated"] is True

    # Consumer signs in immediately
    csrf = get_csrf()
    login = client.post(
        "/api/auth/login",
        json={"uid": "auto_cons1", "password": "UserPass!2026", "portal": "user"},
        headers=auth_headers(csrf),
    )
    assert login.status_code == 200
    csrf = get_csrf()

    # 2. Submit routine expired bread complaint (matching purchase_date=2026-12-08) with blank unreadable image first
    sub = client.post(
        "/api/consumer/cases",
        data={
            "product": "Sample Fresh Bread - 400g",
            "brand": "FreshBake",
            "category": "",
            "batch_number": "BREAD001",
            "purchase_date": "2026-12-08",
            "mfg_date": "2026-12-01",
            "expiry_date": "2026-12-05",
            "symptoms": "None (Product not consumed)",
            "description": "Purchased expired bread packet. Did not eat and have no health issues.",
            "evidence": (io.BytesIO(_make_blank_png()), "blank_photo.png"),
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert sub.status_code == 201
    c_data = sub.get_json()["case"]
    cid = c_data["id"]
    assert c_data["category"] == "Bakery & Bread"
    assert c_data["status"] == "Evidence Processing"
    assert sub.get_json()["investigation_job"] is not None

    # 3. Worker runs auto-queued Job #1 -> Insufficient evidence -> Auto Needs More Evidence
    job1 = worker_instance._claim_next_job()
    assert job1 is not None and job1["case_id"] == cid and job1["trigger_source"] == "auto:submit"
    worker_instance._process_job(job1)
    assert CaseRepository.get_by_id(cid)["status"] == "Needs More Evidence"
    sum1 = client.get(f"/api/consumer/cases/{cid}/investigation-summary?lang=te").get_json()
    assert sum1["complaint_outcome"]["headline"]
    assert "upload_evidence" in sum1["what_to_do_next"]["action_hints"]

    # 4. Identical duplicate upload is skipped cleanly without triggering redundant reinvestigation
    dup_up = client.post(
        f"/api/evidence/cases/{cid}/upload",
        data={"evidence": (io.BytesIO(_make_blank_png()), "blank_dup.png"), "auto_extract": "true"},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert dup_up.status_code == 409
    assert worker_instance._claim_next_job() is None

    # 5. Consumer uploads readable packaging label + invoice -> auto-queues Job #2
    lbl_bytes = (SAMPLE_DIR / "bread_label.png").read_bytes()
    inv_bytes = (SAMPLE_DIR / "bread_invoice.pdf").read_bytes()
    up2 = client.post(
        f"/api/evidence/cases/{cid}/upload",
        data={
            "evidence": [
                (io.BytesIO(lbl_bytes), "bread_label.png"),
                (io.BytesIO(inv_bytes), "bread_invoice.pdf"),
            ],
            "auto_extract": "true",
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert up2.status_code == 201
    assert up2.get_json()["reinvestigation_job"] is not None

    job2 = worker_instance._claim_next_job()
    assert job2 is not None and job2["id"] != job1["id"]
    worker_instance._process_job(job2)
    job_leftover = worker_instance._claim_next_job()
    if job_leftover:
        worker_instance._process_job(job_leftover)

    # Routine sufficient expired evidence -> Auto Resolution Proposed (Recommend Refund Review with INR 45.00)
    after_inv = CaseRepository.get_by_id(cid)
    assert after_inv["status"] == "Resolution Proposed"
    assert after_inv["resolution_decision"] == "Recommend Refund Review"
    assert "45.00" in after_inv["recommended_refund_amount"]

    # 6. Consumer accepts proposed resolution -> Auto-Closed Internal Review!
    acc = client.post(
        f"/api/consumer/cases/{cid}/resolution-response",
        json={"action": "Accept Resolution", "notes": "Thank you for the automated review."},
        headers=auth_headers(csrf),
    )
    assert acc.status_code == 200
    assert acc.get_json()["auto_closed"] is True
    assert acc.get_json()["case_status"] == "Resolved"

    final_sum = client.get(f"/api/consumer/cases/{cid}/investigation-summary").get_json()
    assert final_sum["final_outcome"]["internal_closure_only"] is True
    assert "does not confirm" in final_sum["final_outcome"]["internal_closure_note"].lower()

    pdf = client.get(f"/api/consumer/cases/{cid}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF")

    ev_types = [e["event_type"] for e in WorkflowEventRepository.list_recent(limit=25, case_id=cid)]
    for expected in ("ComplaintSubmitted", "InvestigationQueued", "AdditionalEvidenceRequired", "EvidenceUploaded", "ResolutionProposed", "ResolutionAccepted", "ComplaintReviewClosed"):
        assert expected in ev_types

    # 7. Also verify milk complaint auto-category inference works cleanly
    milk_sub = client.post(
        "/api/consumer/cases",
        data={
            "product": "Full Cream Milk",
            "brand": "DemoFresh Dairy",
            "category": "",
            "description": "Expired milk packet sold.",
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert milk_sub.status_code == 201
    assert milk_sub.get_json()["case"]["category"] == "Dairy & Milk"


def test_exception_escalations_policy_pause_and_retry_limits(client_with_csrf, monkeypatch):
    """
    Test high-risk/symptom escalation, rejection escalation, reinvestigation loop limits,
    automation pause/resume, and unauthorized admin endpoint access.
    """
    client, get_csrf, app, _db, _up = client_with_csrf
    import backend.agents.orchestrator as orch
    monkeypatch.setattr(orch, "get_ollama_health", lambda force_refresh=False: {"ready": False, "ai_state": "offline"})
    monkeypatch.setattr("backend.services.language_service.get_ollama_health", lambda force_refresh=False: {"ready": False})

    csrf = get_csrf()
    client.post("/api/auth/admin/setup", json={"uid": "adm_p", "name": "Adm", "email": "admp@fg.ai", "password": "AdminPass!2026", "confirm": "AdminPass!2026"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/register", json={"uid": "cons_e", "name": "Cons", "email": "conse@fg.ai", "phone": "9876543210", "password": "UserPass!2026", "confirm": "UserPass!2026"}, headers=auth_headers(csrf))
    client.post("/api/auth/login", json={"uid": "cons_e", "password": "UserPass!2026", "portal": "user"}, headers=auth_headers(csrf))
    csrf = get_csrf()

    # Unauthorized consumer cannot access admin automation controls
    assert client.get("/api/admin/automation/policies").status_code == 403
    assert client.post("/api/admin/automation/toggle", json={"enabled": False}, headers=auth_headers(csrf)).status_code == 403

    # 1. Serious health symptoms + foreign contamination -> never auto-resolved, escalated to Human Review/Escalated
    hi = client.post(
        "/api/consumer/cases",
        data={
            "product": "Packaged Juice",
            "category": "Beverages & Juice",
            "symptoms": "severe vomiting and hospital visit",
            "description": "Found broken glass and chemical smell; had vomiting.",
            "evidence": (io.BytesIO((SAMPLE_DIR / "bread_label.png").read_bytes()), "lbl.png"),
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    ).get_json()["case"]["id"]
    j = worker_instance._claim_next_job()
    worker_instance._process_job(j)
    hi_case = CaseRepository.get_by_id(hi)
    assert hi_case["status"] in {"Human Review", "Escalated"}
    assert hi_case["human_intervention_required"] == 1

    # 2. Retry limit escalation after max_auto_evidence_requests reached
    low_cap = client.post(
        "/api/consumer/cases",
        data={"product": "Curd Cup", "description": "Spoiled smell", "evidence": (io.BytesIO(_make_blank_png()), "b1.png")},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    ).get_json()["case"]["id"]
    with transaction() as conn:
        conn.execute("UPDATE cases SET auto_evidence_requests_count = 2 WHERE id = ?", (low_cap,))
    j_cap = worker_instance._claim_next_job()
    worker_instance._process_job(j_cap)
    assert CaseRepository.get_by_id(low_cap)["status"] == "Escalated"

    # 3. Consumer rejection routes to Human Review and notifies admin
    rej_id = client.post(
        "/api/consumer/cases",
        data={
            "product": "Fresh Wheat Bread",
            "purchase_date": "2026-12-09",
            "expiry_date": "2026-12-05",
            "batch_number": "BREAD001",
            "symptoms": "None",
            "description": "Expired bread sold to me.",
            "evidence": [
                (io.BytesIO((SAMPLE_DIR / "bread_label.png").read_bytes()), "bread_label.png"),
                (io.BytesIO((SAMPLE_DIR / "bread_invoice.pdf").read_bytes()), "bread_invoice.pdf"),
            ],
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    ).get_json()["case"]["id"]
    worker_instance._process_job(worker_instance._claim_next_job())
    assert CaseRepository.get_by_id(rej_id)["status"] == "Resolution Proposed"

    rej_resp = client.post(
        f"/api/consumer/cases/{rej_id}/resolution-response",
        json={"action": "Reject Resolution", "notes": "Amount does not cover delivery fee."},
        headers=auth_headers(csrf),
    )
    assert rej_resp.status_code == 200
    assert rej_resp.get_json()["case_status"] == "Human Review"

    # 4. Admin pauses automation -> new complaints do NOT auto-queue
    adm = app.test_client()
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    adm.post("/api/auth/login", json={"uid": "adm_p", "password": "AdminPass!2026", "portal": "admin"}, headers=auth_headers(ac))
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    tog = adm.post("/api/admin/automation/toggle", json={"enabled": False}, headers=auth_headers(ac))
    assert tog.status_code == 200 and tog.get_json()["enabled"] is False

    paused_sub = client.post("/api/consumer/cases", json={"product": "Atta 1kg", "description": "Moisture inside"}, headers=auth_headers(csrf)).get_json()
    assert paused_sub["case"]["status"] == "Submitted"
    assert paused_sub["investigation_job"] is None

    # Resume automation and check monitoring dashboard
    adm.post("/api/admin/automation/toggle", json={"enabled": True}, headers=auth_headers(ac))
    dash = adm.get("/api/admin/dashboard").get_json()
    assert dash["automation"]["enabled"] is True
    assert dash["kpis"]["auto_proposed_resolutions"] >= 1
    assert len(dash["automation"]["recent_events"]) >= 3
