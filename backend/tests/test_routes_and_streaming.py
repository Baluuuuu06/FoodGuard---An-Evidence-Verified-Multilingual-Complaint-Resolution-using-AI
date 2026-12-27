"""Expanded API coverage for consumer modules, assistant streaming, evidence, profile, and admin endpoints."""
import io
from pathlib import Path

from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def _bootstrap_users(client, app, get_csrf):
    csrf = get_csrf()
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "adm_r", "name": "Adm R", "email": "admr@sacet.ac.in", "password": "AdminRPass!2026", "confirm": "AdminRPass!2026"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.post(
        "/api/auth/register",
        json={"uid": "cons_r", "name": "Cons R", "email": "consr@sacet.ac.in", "phone": "9876543210", "password": "ConsRPass!2026", "confirm": "ConsRPass!2026"},
        headers=auth_headers(csrf),
    )
    client.post("/api/admin/users/cons_r/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))


def test_consumer_modules_assistant_stream_profile_and_evidence(client_with_csrf, monkeypatch):
    client, get_csrf, app, _db, _up = client_with_csrf
    _bootstrap_users(client, app, get_csrf)

    monkeypatch.setattr(
        "backend.routes.assistant_routes.get_ollama_health",
        lambda force_refresh=False: {"ready": False, "ai_state": "offline", "status": "Offline", "model": "qwen2.5:1.5b"},
    )

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "cons_r", "password": "ConsRPass!2026"}, headers=auth_headers(csrf))
    csrf = get_csrf()

    # Profile GET/PUT & change password
    assert client.get("/api/auth/profile").status_code == 200
    assert client.put(
        "/api/auth/profile",
        json={"name": "Consumer Updated", "phone": "9988776655", "language_pref": "te", "theme_pref": "dark"},
        headers=auth_headers(csrf),
    ).status_code == 200
    assert client.post(
        "/api/auth/change-password",
        json={"currentPassword": "ConsRPass!2026", "newPassword": "ConsRPassNew!2026", "confirmPassword": "ConsRPassNew!2026"},
        headers=auth_headers(csrf),
    ).status_code == 200

    # Create case & upload evidence via /api/evidence endpoint
    c_res = client.post(
        "/api/consumer/cases",
        json={"product": "Sample Fresh Bread - 400g", "description": "Bread mold", "purchase_date": "2026-12-09", "expiry_date": "2026-12-05"},
        headers=auth_headers(csrf),
    )
    cid = c_res.get_json()["case"]["id"]

    up = client.post(
        f"/api/evidence/cases/{cid}/upload",
        data={
            "evidence": [
                (io.BytesIO((SAMPLE_DIR / "bread_label.png").read_bytes()), "bread_label.png"),
                (io.BytesIO((SAMPLE_DIR / "bread_invoice.pdf").read_bytes()), "bread_invoice.pdf"),
            ]
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    items = up.get_json()["items"]
    assert len(items) == 2

    # Consumer verification modules
    assert client.post("/api/consumer/expiry/verify", json={"case_id": cid}, headers=auth_headers(csrf)).status_code == 200
    assert client.post("/api/consumer/invoice/analyze", json={"case_id": cid}, headers=auth_headers(csrf)).status_code == 200
    assert client.post("/api/consumer/image/analyze", json={"case_id": cid}, headers=auth_headers(csrf)).status_code == 200
    assert client.post("/api/consumer/risk/assess", json={"case_id": cid}, headers=auth_headers(csrf)).status_code == 200
    assert client.get("/api/consumer/awareness").status_code == 200

    # Assistant chat + SSE streaming + clear
    assert client.get("/api/assistant/messages").status_code == 200
    chat = client.post("/api/assistant/chat", json={"message": "What does Best Before mean?", "case_id": cid}, headers=auth_headers(csrf))
    assert chat.status_code == 200
    stream = client.post("/api/assistant/chat/stream", json={"message": "Expiry rules?", "case_id": cid}, headers=auth_headers(csrf))
    assert stream.status_code == 200
    assert b"data:" in stream.data
    assert client.delete("/api/assistant/messages", headers=auth_headers(csrf)).status_code == 200

    # Withdraw & reopen case + delete evidence
    assert client.post(f"/api/consumer/cases/{cid}/withdraw", json={"reason": "Testing"}, headers=auth_headers(csrf)).status_code == 200
    assert client.post(f"/api/consumer/cases/{cid}/reopen", json={"reason": "Reopen"}, headers=auth_headers(csrf)).status_code == 200


def test_admin_endpoints_and_password_reset(client_with_csrf):
    client, get_csrf, app, _db, _up = client_with_csrf
    _bootstrap_users(client, app, get_csrf)

    adm = app.test_client()
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    adm.post("/api/auth/login", json={"uid": "adm_r", "password": "AdminRPass!2026"}, headers=auth_headers(ac))
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]

    assert adm.get("/api/admin/dashboard").status_code == 200
    assert adm.get("/api/admin/users/cons_r/history").status_code == 200
    rp = adm.post("/api/admin/users/cons_r/reset-password", json={}, headers=auth_headers(ac))
    assert rp.status_code == 200
    assert "temporary_password" in rp.get_json()

    assert adm.get("/api/admin/evidence").status_code == 200
    assert adm.get("/api/admin/risk-monitoring").status_code == 200
    assert adm.get("/api/admin/duplicates").status_code == 200
    assert adm.get("/api/admin/analytics").status_code == 200
    assert adm.get("/api/admin/agents/logs").status_code == 200
    assert adm.get("/api/health").status_code == 200
