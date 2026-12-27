"""Phase 19 & 24: Expanded tests for RBAC, evidence fixtures, notifications, KB, escalations, and exports."""
import io
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

from backend.services.extraction_service import _extract_image_ocr, _extract_pdf
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def _setup_admin_and_two_users(client, app, get_csrf):
    csrf = get_csrf()
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "adm_cov", "name": "Admin Cov", "email": "admcov@sacet.ac.in", "password": "AdminCovPass!2026", "confirm": "AdminCovPass!2026"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    for uid, email in [("user_alpha", "alpha@sacet.ac.in"), ("user_beta", "beta@sacet.ac.in")]:
        client.post(
            "/api/auth/register",
            json={"uid": uid, "name": uid, "email": email, "phone": "9876543210", "password": "UserPass!2026", "confirm": "UserPass!2026"},
            headers=auth_headers(csrf),
        )
        client.post(f"/api/admin/users/{uid}/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))


def test_unauthorized_admin_api_and_cross_user_evidence_isolation(client_with_csrf):
    client_a, get_csrf, app, _db, _up = client_with_csrf
    _setup_admin_and_two_users(client_a, app, get_csrf)

    # Login user_alpha
    csrf_a = get_csrf()
    client_a.post("/api/auth/login", json={"uid": "user_alpha", "password": "UserPass!2026"}, headers=auth_headers(csrf_a))
    csrf_a = get_csrf()

    # Consumer blocked from admin endpoints (403)
    assert client_a.get("/api/admin/dashboard").status_code == 403
    assert client_a.get("/api/admin/users").status_code == 403
    assert client_a.get("/api/system/diagnostics").status_code == 403

    # User alpha submits complaint with bread_label.png
    img_bytes = (SAMPLE_DIR / "bread_label.png").read_bytes()
    sub = client_a.post(
        "/api/consumer/cases",
        data={"product": "Bread", "description": "Test", "evidence": (io.BytesIO(img_bytes), "bread_label.png")},
        headers=auth_headers(csrf_a),
        content_type="multipart/form-data",
    )
    assert sub.status_code == 201
    cid = sub.get_json()["case"]["id"]
    detail = client_a.get(f"/api/consumer/cases/{cid}").get_json()
    eid = detail["evidence"][0]["id"]

    # User alpha can access their own evidence & verify integrity
    assert client_a.get(f"/api/evidence/{eid}/content").status_code == 200
    ver = client_a.get(f"/api/evidence/{eid}/verify-integrity").get_json()
    assert ver["integrity_verified"] is True

    # User beta cannot access user alpha's case or evidence
    client_b = app.test_client()
    csrf_b = client_b.get("/api/auth/session").get_json()["csrfToken"]
    client_b.post("/api/auth/login", json={"uid": "user_beta", "password": "UserPass!2026"}, headers=auth_headers(csrf_b))
    assert client_b.get(f"/api/consumer/cases/{cid}").status_code == 404
    assert client_b.get(f"/api/evidence/{eid}/content").status_code == 403
    assert client_b.get(f"/api/evidence/{eid}/verify-integrity").status_code == 403


def test_real_and_synthetic_evidence_edge_cases(tmp_path):
    # Blank white image -> No Readable Text
    blank = tmp_path / "blank.png"
    Image.new("RGB", (300, 200), "white").save(blank)
    res_blank = _extract_image_ocr(blank)
    assert res_blank["status"] == "No Readable Text"

    # Blurry label image
    src = Image.open(SAMPLE_DIR / "milk_label.png").filter(ImageFilter.GaussianBlur(radius=3))
    blurry = tmp_path / "blurry.png"
    src.save(blurry)
    res_blur = _extract_image_ocr(blurry)
    assert res_blur["status"] in {"Extracted", "No Readable Text"}

    # All 4 real sample invoices parse cleanly
    for fname in ("bread_invoice.pdf", "milk_invoice.pdf", "juice_invoice.pdf", "biscuits_invoice.pdf"):
        pdf_res = _extract_pdf(SAMPLE_DIR / fname)
        assert pdf_res["status"] == "Extracted"
        assert pdf_res["metadata"]["invoice_analysis"]["readable"] is True


def test_knowledge_base_escalations_notifications_and_exports(client_with_csrf):
    client, get_csrf, app, _db, _up = client_with_csrf
    _setup_admin_and_two_users(client, app, get_csrf)

    # Admin logs in
    adm = app.test_client()
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    adm.post("/api/auth/login", json={"uid": "adm_cov", "password": "AdminCovPass!2026"}, headers=auth_headers(ac))
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]

    # Add & archive & search KB doc
    kb_add = adm.post(
        "/api/admin/knowledge",
        json={"title": "FSSAI Cold Chain Note", "source": "FSSAI", "category": "Storage", "body": "Keep dairy chilled below 5 degrees Celsius to prevent spoilage."},
        headers=auth_headers(ac),
    )
    assert kb_add.status_code == 201
    doc_id = kb_add.get_json()["id"]
    rag = adm.post("/api/admin/knowledge/search", json={"query": "dairy chilled spoilage"}, headers=auth_headers(ac)).get_json()
    assert any(c["doc_id"] == doc_id for c in rag["chunks"])
    assert adm.patch(f"/api/admin/knowledge/{doc_id}", json={"status": "Archived"}, headers=auth_headers(ac)).status_code == 200

    # Consumer submits case
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "user_alpha", "password": "UserPass!2026"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    c_res = client.post("/api/consumer/cases", json={"product": "Milk 500ml", "description": "Sour smell"}, headers=auth_headers(csrf))
    cid = c_res.get_json()["case"]["id"]

    # Check unread notification & mark read
    notifs = client.get("/api/consumer/notifications").get_json()
    assert notifs["unread"] >= 1
    client.post("/api/consumer/notifications/read", json={}, headers=auth_headers(csrf))
    assert client.get("/api/consumer/notifications").get_json()["unread"] == 0

    # Admin escalates case & updates follow-up
    esc = adm.post(
        "/api/admin/escalations",
        json={"case_id": cid, "reason": "Cold-chain audit needed", "priority": "Urgent", "responsible_reviewer": "adm_cov"},
        headers=auth_headers(ac),
    )
    assert esc.status_code == 201
    esc_id = esc.get_json()["id"]
    assert adm.patch(f"/api/admin/escalations/{esc_id}", json={"follow_up_status": "In Progress"}, headers=auth_headers(ac)).status_code == 200

    # Admin CSV & PDF export + diagnostics
    assert adm.get("/api/admin/export.csv?status=Escalated").status_code == 200
    assert adm.get(f"/api/admin/cases/{cid}/report.pdf").data.startswith(b"%PDF-")
    assert adm.get("/api/system/diagnostics").status_code == 200
