"""Targeted regression tests for FG-2026-0007 accuracy, document classification, and dual milk scenarios."""
import io
from pathlib import Path
from PIL import Image, ImageDraw
from pypdf import PdfReader

from backend.models.database import get_connection
from backend.models.repositories import CaseRepository, PolicyRepository
from backend.services.decision_engine import evaluate_autonomous_policy
from backend.services.language_service import _detect_translation_hallucinations
from backend.services.parser_service import (
    classify_document_type,
    codes_match_with_ocr_tolerance,
    extract_expiry_fields,
    extract_invoice_fields,
)
from backend.services.report_service import generate_case_pdf_report
from backend.services.worker_service import worker_instance
from backend.tests.conftest import auth_headers


def _make_milk_label_png(batch_text: str = "MlLK002") -> bytes:
    img = Image.new("RGB", (620, 260), "white")
    draw = ImageDraw.Draw(img)
    lines = [
        "DemoFresh Dairy",
        "FULL CREAM MILK - 500 ml",
        f"Batch No: {batch_text}",
        "Mfg. Date : 15-12-2026",
        "Exp. Date",
        "17-12-2026",
        "MRP: INR 35.00",
        "DEMO ONLY - FICTIONAL TEST",
    ]
    y = 14
    for ln in lines:
        draw.text((16, y), ln, fill="black")
        y += 28
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_simple_pdf_bytes(lines: list[str]) -> bytes:
    """Create a clean text-selectable minimal PDF without external tools."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 780
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 18
    c.save()
    return buf.getvalue()


def test_parsers_doc_classification_batch_ambiguity_and_fg7_translation():
    # 1. Investigation report must be classified as investigation_report and NOT invoice
    report_text = (
        "FoodGuard AI — Complaint Resolution & Investigation Report\n"
        "Tracking ID: FG-2026-0006\n"
        "1. Executive Investigation Summary\n"
        "Automated photo analysis reads printed text only; invoice text is separate.\n"
        "Purchase Date: 2026-12-19 | Batch: MILK001\n"
    )
    cls = classify_document_type(report_text, "FG-2026-0006_report.pdf", "pdf")
    assert cls["doc_type"] == "investigation_report"

    # 2. Prose 'invoice text' must NEVER yield Invoice #text
    prose_inv = extract_invoice_fields("Please attach invoice text verification copy for review.")
    assert prose_inv["fields"]["invoice_number"] == ""

    # 3. MILK002 vs MlLK002 OCR ambiguity tolerance (I vs l vs 1)
    matched, norm_used = codes_match_with_ocr_tolerance("MILK002", "MlLK002")
    assert matched is True and norm_used is True

    # 4. Dotted Mfg. Date & newline Exp. Date extraction
    swollen_ocr = (
        "Batch No. : MILK002\n"
        "Mfg. Date : 15-12-2026\n"
        "Exp. Date\n"
        "17-12-2026\n"
        "Full Cream Milk\n"
        "500 ml\n"
    )
    exp = extract_expiry_fields(swollen_ocr)
    assert exp["batch_number"] == "MILK002"
    assert exp["manufacturing_date"]["iso"] == "2026-12-15"
    assert exp["expiry_date"]["iso"] == "2026-12-17"

    # 5. FG-2026-0007 Telugu translation hallucination checks
    fg7_te = (
        "నేను 20-12-2026 తేదీన చీరాలలోని డెమోమార్ట్ సూపర్ మార్కెట్‌లో డెమోఫ్రెష్ డైరీకి చెందిన "
        "500 మిల్లీలీటర్ల పాల ప్యాకెట్‌ను 35 రూపాయలకు కొనుగోలు చేశాను. "
        "ప్యాకెట్‌పై తయారీ తేదీ 15-12-2026 మరియు గడువు తేదీ 17-12-2026 అని ఉంది. "
        "నేను ఆ పాలను తాగలేదు మరియు నాకు ఎలాంటి ఆరోగ్య సమస్యలు లేవు. "
        "దయచేసి నా ఫిర్యాదును పరిశీలించి నాకు 35 రూపాయల రీఫండ్ ఇప్పించండి."
    )
    fg7_bad = (
        "I did not buy the 500 ml packet of DemoFresh Dairy's Full Cream Milk on December 20, 2026. "
        "I did not drink it. I am returning this product and will refund 35 rupees."
    )
    warns = _detect_translation_hallucinations(
        fg7_te,
        fg7_bad,
        {"brand": "DemoFresh Dairy", "seller_name": "DemoMart Supermarket", "mfg_date": "2026-12-15"},
    )
    joined = " | ".join(warns).lower()
    assert "did not buy" in joined
    assert "will refund" in joined
    assert "returned" in joined
    assert "no health issues" in joined
    assert "demomart supermarket" in joined

    # 6. Risk score 53 MUST NEVER falsely claim '53 meets or exceeds threshold 70'
    pol = dict(PolicyRepository.DEFAULTS)
    decision = evaluate_autonomous_policy(
        {"product": "Full Cream Milk", "description": "Refund requested", "auto_evidence_requests_count": 0, "auto_reinvestigations_count": 0},
        {
            "sufficient": True,
            "serious_symptoms": False,
            "contamination_suspected": False,
            "prompt_injection_detected": False,
            "integrity_ok": True,
            "significant_contradictions": False,
            "mismatch_count": 0,
            "translation_affects_decision": False,
            "legal_or_reg_request": False,
            "has_demo_fixture": True,
            "invoice_amount": "INR 35.00",
            "spoilage_reported": True,
            "missing_codes": [],
            "missing_instructions": {"en": "", "te": "", "hi": ""},
        },
        {"expired_before_purchase": True, "evaluated_date": "2026-12-17", "days_expired_before_purchase": 3},
        {"risk_level": "High", "score": 53, "requires_urgent_review": False},
        [],
        pol,
    )
    assert "53/100" not in decision.get("reason", "") or "exceeds" not in decision.get("reason", "").lower()
    assert "70" not in decision.get("reason", "")


def test_milk_wrong_report_then_correct_label_invoice_zero_admin_flow(client_with_csrf, monkeypatch):
    """
    Section 7 Both Milk Scenarios:
    1) Uploading prior FG-2026-0006_report.pdf notifies wrong document type, skips invoice extraction, routes to Needs More Evidence.
    2) Replacing it with valid MILK002 label + INR 35 milk invoice auto-reinvestigates, tolerates MlLK002 OCR, proposes INR 35 refund, auto-closes on accept, and generates consumer-first PDF!
    """
    client, get_csrf, _app, _db, _up = client_with_csrf
    import backend.agents.orchestrator as orch
    monkeypatch.setattr(orch, "get_ollama_health", lambda force_refresh=False: {"ready": False, "ai_state": "offline"})
    monkeypatch.setattr("backend.services.language_service.get_ollama_health", lambda force_refresh=False: {"ready": False})

    csrf = get_csrf()
    client.post(
        "/api/auth/register",
        json={"uid": "milk_user", "name": "Milk Consumer", "email": "milk@example.com", "phone": "9876543210", "password": "UserPass!2026", "confirm": "UserPass!2026"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "milk_user", "password": "UserPass!2026", "portal": "user"}, headers=auth_headers(csrf))
    csrf = get_csrf()

    # Scenario 1: Upload previous investigation report PDF + milk label
    fake_report_pdf = _make_simple_pdf_bytes([
        "FoodGuard AI — Complaint Resolution & Investigation Report",
        "Tracking ID: FG-2026-0006",
        "1. Executive Investigation Summary",
        "Purchase Date: 2026-12-19 Batch: MILK001",
    ])
    label_png = _make_milk_label_png("MlLK002")

    sub = client.post(
        "/api/consumer/cases",
        data={
            "product": "Full Cream Milk",
            "brand": "DemoFresh Dairy",
            "category": "",
            "batch_number": "MILK002",
            "purchase_date": "2026-12-20",
            "mfg_date": "2026-12-15",
            "expiry_date": "2026-12-17",
            "seller_name": "DemoMart Supermarket",
            "symptoms": "None",
            "description": "Purchased expired Full Cream Milk packet for 35 rupees. Did not drink and no health issues. Please refund 35 rupees.",
            "evidence": [
                (io.BytesIO(label_png), "MILK002_sample_label.png"),
                (io.BytesIO(fake_report_pdf), "FG-2026-0006_report.pdf"),
            ],
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert sub.status_code == 201
    cid = sub.get_json()["case"]["id"]
    assert sub.get_json()["case"]["category"] == "Dairy & Milk"

    j1 = worker_instance._claim_next_job()
    worker_instance._process_job(j1)

    c1 = CaseRepository.get_by_id(cid)
    assert c1["status"] == "Needs More Evidence"
    sum1 = client.get(f"/api/consumer/cases/{cid}/investigation-summary").get_json()
    assert sum1["evidence_verification"]["invoice"]["checked"] is False
    assert any("report" in m.lower() for m in sum1["evidence_buckets"]["missing"])

    # Locate the wrong report attachment ID and replace it with a real matching milk invoice
    wrong_ev = next(it for it in sum1["evidence_verification"]["items"] if it["name"] == "FG-2026-0006_report.pdf")
    assert wrong_ev["extraction_status"] == "Wrong Document Type"

    real_milk_invoice = _make_simple_pdf_bytes([
        "SYNTHETIC TEST INVOICE - DEMO ONLY",
        "DemoMart Supermarket",
        "Invoice No: INV-MILK-002",
        "Purchase Date: 2026-12-20",
        "Product: Full Cream Milk - 500 ml",
        "Batch: MILK002",
        "Quantity: 1",
        "Total: INR 35.00",
    ])
    rep = client.post(
        f"/api/evidence/{wrong_ev['id']}/replace",
        data={"evidence": (io.BytesIO(real_milk_invoice), "milk_invoice.pdf")},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert rep.status_code == 201

    j2 = worker_instance._claim_next_job()
    assert j2 is not None and j2["id"] != j1["id"]
    worker_instance._process_job(j2)

    # Scenario 2: Automatically proposed refund review (INR 35.00), Moderate risk (48/100, no false mismatch/53>=70)
    c2 = CaseRepository.get_by_id(cid)
    assert c2["status"] == "Resolution Proposed"
    assert c2["resolution_decision"] == "Recommend Refund Review"
    assert "35.00" in c2["recommended_refund_amount"]
    assert c2["risk_score"] < 50

    # Accept -> Automatically Resolved without Admin
    acc = client.post(
        f"/api/consumer/cases/{cid}/resolution-response",
        json={"action": "Accept Resolution", "notes": "Verified INR 35 refund review accepted."},
        headers=auth_headers(csrf),
    )
    assert acc.status_code == 200
    assert acc.get_json()["case_status"] == "Resolved"

    # Consumer-friendly PDF report has Page 1 consumer outcome and Technical Appendix separated
    pdf_resp = client.get(f"/api/consumer/cases/{cid}/report.pdf")
    assert pdf_resp.status_code == 200
    reader = PdfReader(io.BytesIO(pdf_resp.data))
    p1 = reader.pages[0].extract_text() or ""
    assert "Consumer Outcome" in p1
    assert "Exact Next Action" in p1
    full_txt = "\n".join(pg.extract_text() or "" for pg in reader.pages)
    assert "Technical Appendix" in full_txt
