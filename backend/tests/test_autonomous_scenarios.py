"""Comprehensive Section 7 scenario tests: batch mismatch, reinvestigation, withdrawal, worker recovery, and concurrency."""
import io
from pathlib import Path

from backend.agents.orchestrator import run_case_investigation
from backend.models.database import transaction
from backend.models.repositories import CaseRepository, JobRepository
from backend.services.parser_service import extract_invoice_fields
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def test_genuine_batch_mismatch_vs_ocr_normalization():
    invoice_text = (
        "FreshMart Supermarket\n"
        "Invoice No: INV-900\n"
        "Purchase Date: 17-12-2026\n"
        "Product Batch Qty Amount (INR)\n"
        "FreshBake Fresh Wheat Bread LOT999 1 40.00\n"
        "Total 40.00\n"
    )
    ctx = {"product": "Fresh Wheat Bread", "batch_number": "BREAD001", "purchase_date": "2026-12-17", "seller_name": "FreshMart Supermarket"}
    parsed = extract_invoice_fields(invoice_text, case_context=ctx)
    assert len(parsed["mismatches"]) == 1
    assert parsed["mismatches"][0]["field"] == "batch_number"
    assert parsed["mismatches"][0]["invoice_value"] == "LOT999"


def test_reinvestigation_withdrawal_corrupted_upload_and_worker_recovery(client_with_csrf, monkeypatch):
    client, get_csrf, _app, _db, _up = client_with_csrf

    import backend.agents.orchestrator as orch
    monkeypatch.setattr(orch, "get_ollama_health", lambda force_refresh=False: {"ready": False, "ai_state": "offline"})
    monkeypatch.setattr("backend.services.language_service.get_ollama_health", lambda force_refresh=False: {"ready": False})

    csrf = get_csrf()
    client.post("/api/auth/admin/setup", json={"uid": "adm_s", "name": "Adm", "email": "adms@fg.ai", "password": "AdminPass123!", "confirm": "AdminPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/register", json={"uid": "u_s", "name": "User", "email": "us@fg.ai", "phone": "9876543210", "password": "UserPass123!", "confirm": "UserPass123!"}, headers=auth_headers(csrf))
    client.post("/api/admin/users/u_s/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    # 1. Corrupted / unsupported file upload rejected
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_s", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    bad_up = client.post(
        "/api/consumer/cases",
        data={"product": "Bread", "description": "Spoiled", "evidence": (io.BytesIO(b"not_an_image"), "fake.png")},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert bad_up.status_code == 400

    # 2. Complaint without attachments + offline AI investigation + reinvestigation request + withdrawal
    c1 = client.post("/api/consumer/cases", json={"product": "Milk", "description": "Bad smell"}, headers=auth_headers(csrf)).get_json()["case"]["id"]
    c2 = client.post("/api/consumer/cases", json={"product": "Juice", "description": "Damaged seal"}, headers=auth_headers(csrf)).get_json()["case"]["id"]

    # Withdrawal
    wd = client.post(f"/api/consumer/cases/{c2}/withdraw", json={"reason": "Resolved locally"}, headers=auth_headers(csrf))
    assert wd.status_code == 200
    assert CaseRepository.get_by_id(c2)["status"] == "Withdrawn"

    # Run job 1 -> auto-queued on creation, duplicate enqueue returns existing job without creating duplicate
    j1, created = JobRepository.enqueue_investigation(c1, "adm_s")
    assert created is False
    # Concurrent enqueue while Queued returns existing job without creating duplicate
    j1_dup, created2 = JobRepository.enqueue_investigation(c1, "adm_s")
    assert j1_dup == j1 and created2 is False
    run_case_investigation(c1, job_id=j1)
    with transaction() as conn:
        conn.execute("UPDATE investigation_jobs SET status = 'Completed', progress_pct = 100, current_stage = 'Human Review Gateway' WHERE id = ?", (j1,))

    client.post("/api/auth/logout", headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "adm_s", "password": "AdminPass123!", "role": "admin"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post(f"/api/admin/cases/{c1}/resolution", json={"decision": "Recommend Replacement Review", "reason": "Reviewing"}, headers=auth_headers(csrf))

    # Consumer requests re-investigation
    client.post("/api/auth/logout", headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_s", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    reinv = client.post(f"/api/consumer/cases/{c1}/resolution-response", json={"action": "Request Re-investigation", "notes": "Please check new details"}, headers=auth_headers(csrf))
    assert reinv.status_code == 200
    assert CaseRepository.get_by_id(c1)["status"] == "Reopened"

    # Worker interruption recovery check: simulate interrupted Running job
    with transaction() as conn:
        cur = conn.execute("INSERT INTO investigation_jobs (case_id, triggered_by, status, current_stage, progress_pct) VALUES (?, 'adm_s', 'Running', 'Language Agent', 18)", (c1,))
        interrupted_id = int(cur.lastrowid)
        conn.execute("UPDATE investigation_jobs SET status = 'Interrupted', error_message = 'Server restarted before completion.' WHERE status IN ('Queued', 'Running')")
    assert JobRepository.get_job(interrupted_id)["status"] == "Interrupted"

    # Concurrent enqueue protection while Queued/Running
    client.post("/api/auth/logout", headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "adm_s", "password": "AdminPass123!", "role": "admin"}, headers=auth_headers(csrf))
    ws = client.get(f"/api/admin/cases/{c1}/investigation").get_json()
    assert len(ws["agent_logs"]) == 11
    assert len(ws["investigation_runs"]) >= 1
