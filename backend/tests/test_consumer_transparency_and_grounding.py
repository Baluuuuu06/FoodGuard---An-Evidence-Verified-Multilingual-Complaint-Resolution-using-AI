"""Tests for consumer investigation transparency, resolution workflow, and AI grounding safeguards."""
import io
from pathlib import Path
from PIL import Image

from backend.agents.orchestrator import run_case_investigation
from backend.models.repositories import CaseRepository
from backend.services.language_service import _detect_translation_hallucinations, infer_food_category
from backend.services.parser_service import evaluate_expiry_status
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def test_translation_hallucination_detector_flags_french_bread_and_discard():
    orig = (
        "నేను 17-12-2026 తేదీన ఫ్రెష్‌మార్ట్ సూపర్ మార్కెట్‌లో ఫ్రెష్‌బేక్ బ్రెడ్ ప్యాకెట్ కొనుగోలు చేశాను. "
        "ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది."
    )
    bad_trans = (
        "I bought a packet of French bread on December 17, 2026. "
        "I threw away the opened package and returned my purchase."
    )
    warnings = _detect_translation_hallucinations(
        orig, bad_trans, {"brand": "FreshBake", "product": "Fresh Wheat Bread"}
    )
    assert any("discarding" in w.lower() for w in warnings)
    assert any("returned" in w.lower() for w in warnings)
    assert any("french bread" in w.lower() for w in warnings)


def test_expiry_provenance_distinguishes_consumer_reported_from_ocr():
    res_reported = evaluate_expiry_status("", user_confirmed_str="2026-12-12", purchase_str="2026-12-17")
    assert res_reported["expiry_verified"] is False
    assert res_reported["expiry_source"] == "consumer_reported"
    assert res_reported["expired_before_purchase"] is True
    assert res_reported["days_expired_before_purchase"] == 5

    res_ocr = evaluate_expiry_status("2026-12-12", user_confirmed_str="2026-12-12", purchase_str="2026-12-17")
    assert res_ocr["expiry_verified"] is True
    assert res_ocr["expiry_source"] == "extracted_evidence"


def test_critic_flags_unverified_and_consumer_summary_ownership_and_lifecycle(client_with_csrf, monkeypatch):
    client, get_csrf, _app, _db, _up = client_with_csrf

    import backend.agents.orchestrator as orch

    monkeypatch.setattr(orch, "get_ollama_health", lambda force_refresh=False: {"ready": True, "ai_state": "online"})
    monkeypatch.setattr(
        "backend.services.language_service.get_ollama_health",
        lambda force_refresh=False: {"ready": True, "ai_state": "online"},
    )
    monkeypatch.setattr(
        "backend.services.language_service.generate_chat",
        lambda *a, **kw: "I bought a packet of French bread on 17-12-2026. I threw away the opened package and returned my purchase.",
    )

    def fake_structured(prompt, required_keys, max_retries=2):
        if "audit_verdict" in required_keys:
            return {"audit_verdict": "Pass", "unsupported_claims": [], "missing_evidence": []}, 0, ""
        if "recommendation" in required_keys:
            return {
                "recommendation": "Replacement Review",
                "rationale": "The image shows mold and this is a violation of FSSAI guidelines.",
                "cited_evidence": ["bread.png"],
                "uncertainty": "None",
            }, 0, ""
        return {"consistency_summary": {"consistent": ["Bread"]}, "flagged_contradictions": [], "uncertainty": []}, 0, ""

    monkeypatch.setattr(orch, "generate_structured_json", fake_structured)

    # Setup admin & two consumers (alice, bob)
    csrf = get_csrf()
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "admin1", "name": "Admin One", "email": "admin1@sacet.ac.in", "password": "AdminPass123!", "confirm": "AdminPass123!"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    for uid in ("alice", "bob"):
        client.post(
            "/api/auth/register",
            json={"uid": uid, "name": uid.title(), "email": f"{uid}@sacet.ac.in", "phone": "9876543210", "password": "UserPass123!", "confirm": "UserPass123!"},
            headers=auth_headers(csrf),
        )
        client.post(f"/api/admin/users/{uid}/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    # 1. Consumer submits Telugu FreshBake complaint with blank/unreadable photo
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "alice", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    telugu_desc = (
        "నేను 17-12-2026 తేదీన చీరాలలోని ఫ్రెష్‌మార్ట్ సూపర్ మార్కెట్‌లో ఫ్రెష్‌బేక్ బ్రెడ్ ప్యాకెట్ కొనుగోలు చేశాను. "
        "ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది."
    )
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buf, format="PNG")
    blank_bytes = buf.getvalue()
    resp = client.post(
        "/api/consumer/cases",
        data={
            "product": "Fresh Wheat Bread",
            "brand": "FreshBake",
            "category": "Bakery & Bread",
            "purchase_date": "2026-12-17",
            "expiry_date": "2026-12-12",
            "description": telugu_desc,
            "evidence": (io.BytesIO(blank_bytes), "bread.png"),
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    cid = resp.get_json()["case"]["id"]
    assert resp.get_json()["case"]["translation_status"] == "uncertain"

    # 2. Run 11-stage investigation
    inv_res = run_case_investigation(cid)
    critic_log = next(a for a in inv_res["agents"] if a["agent_name"] == "Critic Agent")
    assert "Flagged — Human Review Required" in critic_log["findings"]
    assert "Pass" not in critic_log["findings"]

    rec_log = next(a for a in inv_res["agents"] if a["agent_name"] == "Resolution Recommendation Agent")
    assert "violation of" not in rec_log["findings"].lower()
    assert "image shows mold" not in rec_log["findings"].lower()

    # 3. Consumer investigation summary visibility + Telugu localization + ownership isolation
    sum_en = client.get(f"/api/consumer/cases/{cid}/investigation-summary?lang=en")
    assert sum_en.status_code == 200
    s_data = sum_en.get_json()
    assert s_data["investigation"]["completed_stages"] == 11
    assert s_data["evidence_verification"]["expiry"]["verified_by_evidence"] is False
    assert s_data["evidence_verification"]["expiry"]["days_expired_before_purchase"] == 5
    assert s_data["risk_assessment"]["score"] > 0

    sum_te = client.get(f"/api/consumer/cases/{cid}/investigation-summary?lang=te")
    assert sum_te.status_code == 200
    assert sum_te.get_json()["investigation"]["completion_status"] == "పూర్తయింది"

    # Cross-user isolation check
    client.post("/api/auth/logout", headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "bob", "password": "UserPass123!"}, headers=auth_headers(csrf))
    assert client.get(f"/api/consumer/cases/{cid}/investigation-summary").status_code == 404
    csrf = get_csrf()
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    # 4. Admin requests additional evidence -> 5. Consumer uploads invoice -> 6. Admin approves resolution
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "admin1", "password": "AdminPass123!", "role": "admin"}, headers=auth_headers(csrf))
    admin_csrf = get_csrf()
    ws = client.get(f"/api/admin/cases/{cid}/investigation")
    assert ws.status_code == 200
    assert ws.get_json()["final_summary"]["completed_stages"] == 11

    req_ev = client.post(
        f"/api/admin/cases/{cid}/resolution",
        json={"decision": "Request Additional Evidence", "reason": "Please upload clear expiry label or invoice."},
        headers=auth_headers(admin_csrf),
    )
    assert req_ev.status_code == 200
    assert CaseRepository.get_by_id(cid)["status"] == "Needs More Evidence"
    client.post("/api/auth/logout", headers=auth_headers(admin_csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "alice", "password": "UserPass123!"}, headers=auth_headers(csrf))
    alice_csrf = get_csrf()
    invoice_bytes = (SAMPLE_DIR / "bread_invoice.pdf").read_bytes()
    up = client.post(
        f"/api/evidence/cases/{cid}/upload",
        data={
            "evidence": (io.BytesIO(invoice_bytes), "bread_invoice.pdf"),
            "auto_extract": "true",
        },
        headers=auth_headers(alice_csrf),
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    assert CaseRepository.get_by_id(cid)["status"] == "Under Review"
    client.post("/api/auth/logout", headers=auth_headers(alice_csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "admin1", "password": "AdminPass123!", "role": "admin"}, headers=auth_headers(csrf))
    admin_csrf = get_csrf()
    res_ok = client.post(
        f"/api/admin/cases/{cid}/resolution",
        json={
            "decision": "Recommend Refund Review",
            "reason": "Invoice received; refund review approved.",
            "refund_recommended": True,
        },
        headers=auth_headers(admin_csrf),
    )
    assert res_ok.status_code == 200
    client.post("/api/auth/logout", headers=auth_headers(admin_csrf))

    # 7-9. Consumer sees approved decision, notification, and downloads PDF report
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "alice", "password": "UserPass123!"}, headers=auth_headers(csrf))
    final_sum = client.get(f"/api/consumer/cases/{cid}/investigation-summary").get_json()
    assert final_sum["administrator_review"]["approved_resolution"] == "Recommend Refund Review"
    assert "not an automated payment" in final_sum["administrator_review"]["refund_disclaimer"].lower()

    notifs = client.get("/api/consumer/notifications").get_json()["items"]
    assert any("Resolution proposed" in n["title"] for n in notifs)

    pdf = client.get(f"/api/consumer/cases/{cid}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF")
    assert final_sum["complaint_outcome"]["headline"]
    assert "internal" in final_sum["final_outcome"]["internal_closure_note"].lower()
    assert "verified" in final_sum["evidence_buckets"]
    assert "technical_details" in final_sum


def test_milk_category_inference_and_fg6_translation_guardrails():
    assert infer_food_category("Full Cream Milk", "DemoFresh Dairy") == "Dairy & Milk"
    assert infer_food_category("Unknown Item", "", "పాలు ప్యాకెట్ కొనుగోలు") == "Dairy & Milk"
    assert infer_food_category("Orange Juice", "") == "Beverages & Juice"
    assert infer_food_category("Fresh Wheat Bread", "FreshBake") == "Bakery & Bread"
    assert infer_food_category("Mystery Jar", "") == "Other"

    orig_fg6 = (
        "నేను 19-12-2026 తేదీన చీరాలలోని డెమోమార్ట్ సూపర్ మార్కెట్‌లో డెమోఫ్రెష్ డైరీకి చెందిన "
        "500 మిల్లీలీటర్ల పాల ప్యాకెట్‌ను 35 రూపాయలకు కొనుగోలు చేశాను. "
        "ప్యాకెట్‌పై తయారీ తేదీ 14-12-2026 మరియు గడువు తేదీ 16-12-2026 అని ఉంది. "
        "నేను ఆ పాలను తాగలేదు మరియు నాకు ఎలాంటి ఆరోగ్య సమస్యలు లేవు. "
        "దయచేసి నా ఫిర్యాదును పరిశీలించి నా డబ్బును తిరిగి ఇప్పించండి."
    )
    bad_fg6 = (
        "I bought it from DemoMart Supermarket on December 19, 2026. "
        "The price was 500 ml at 35 rupees per liter. "
        "The expiry date is December 14, 2026, and the expiration date is December 16, 2026. "
        "I returned it because of health issues. Please refund my money."
    )
    warnings = _detect_translation_hallucinations(
        orig_fg6,
        bad_fg6,
        {"brand": "DemoFresh Dairy", "product": "Full Cream Milk", "mfg_date": "2026-12-14", "expiry_date": "2026-12-16"},
    )
    joined = " | ".join(warnings).lower()
    assert "returned" in joined
    assert "health issues" in joined
    assert "did not drink" in joined
    assert "manufacturing date" in joined
    assert "per-liter" in joined

