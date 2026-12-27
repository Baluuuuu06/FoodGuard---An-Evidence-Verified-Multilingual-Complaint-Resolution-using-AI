"""Tests for Phase 28 OCR/invoice accuracy, deduplication, corrections, consumer resolution, and multilingual PDFs."""
import io
from pypdf import PdfReader

from backend.models.repositories import CaseRepository
from backend.services.duplicate_service import deduplicate_evidences
from backend.services.parser_service import (
    codes_match_with_ocr_tolerance,
    extract_expiry_fields,
    extract_invoice_fields,
    normalize_ocr_code,
)
from backend.services.report_service import generate_case_pdf_report
from backend.tests.conftest import auth_headers


def test_invoice_tabular_parsing_and_ocr_batch_normalization():
    invoice_text = (
        "SAMPLE INVOICE — DEMO ONLY\n"
        "FreshMart Supermarket\n"
        "Chirala, Andhra Pradesh\n"
        "Invoice No: DEMO-001\n"
        "Purchase Date: 17-12-2026\n"
        "Product Batch Qty Amount (INR)\n"
        "FreshBake Fresh Wheat Bread BREAD001 1 40.00\n"
        "Total 40.00\n"
    )
    ctx = {"product": "Fresh Wheat Bread", "batch_number": "BREAD001", "purchase_date": "2026-12-17", "seller_name": "FreshMart Supermarket"}
    parsed = extract_invoice_fields(invoice_text, case_context=ctx)
    assert parsed["fields"]["product_name"] == "FreshBake Fresh Wheat Bread"
    assert parsed["fields"]["batch_number"] == "BREAD001"
    assert parsed["mismatches"] == []
    assert parsed["is_demo_fixture"] is True

    label_text = "SAMPLE - DEMO ONLY\nFreshBake\nFresh Wheat Bread\nBatch/ Lot:BREADo01\nExpiry Date: 12-12-2026"
    lbl = extract_expiry_fields(label_text)
    assert lbl["batch_number_raw"] == "BREADo01"
    assert lbl["batch_number"] == "BREAD001"
    assert normalize_ocr_code("BREADo01") == "BREAD001"
    matched, used_norm = codes_match_with_ocr_tolerance("BREAD001", "BREADo01")
    assert matched is True and used_norm is True


def test_within_case_deduplication_and_upload_prevention(client_with_csrf):
    client, get_csrf, _app, _db, _up = client_with_csrf
    csrf = get_csrf()
    client.post("/api/auth/admin/setup", json={"uid": "adm_d", "name": "Adm", "email": "admd@fg.ai", "password": "AdminPass123!", "confirm": "AdminPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/register", json={"uid": "u_d", "name": "User", "email": "ud@fg.ai", "phone": "9876543210", "password": "UserPass123!", "confirm": "UserPass123!"}, headers=auth_headers(csrf))
    client.post("/api/admin/users/u_d/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_d", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    r = client.post("/api/consumer/cases", json={"product": "Bread", "description": "Mold on bread"}, headers=auth_headers(csrf))
    cid = r.get_json()["case"]["id"]

    from pathlib import Path
    pdf_bytes = (Path(__file__).resolve().parent.parent.parent / "sample_inputs" / "bread_invoice.pdf").read_bytes()
    up1 = client.post(f"/api/evidence/cases/{cid}/upload", data={"evidence": (io.BytesIO(pdf_bytes), "inv.pdf")}, headers=auth_headers(csrf), content_type="multipart/form-data")
    assert up1.status_code == 201
    up_dup = client.post(f"/api/evidence/cases/{cid}/upload", data={"evidence": (io.BytesIO(pdf_bytes), "inv_copy.pdf")}, headers=auth_headers(csrf), content_type="multipart/form-data")
    assert up_dup.status_code == 409
    assert "duplicate" in up_dup.get_json()["error"].lower()

    dedup = deduplicate_evidences([
        {"id": 1, "digest": "aaa", "name": "a.jpg", "verification_status": "Pending Review"},
        {"id": 2, "digest": "bbb", "name": "b.pdf", "verification_status": "Pending Review"},
        {"id": 3, "digest": "ccc", "name": "c.png", "verification_status": "Pending Review"},
        {"id": 4, "digest": "bbb", "name": "b.pdf", "verification_status": "Human Reviewed"},
        {"id": 5, "digest": "ccc", "name": "c.png", "verification_status": "Human Reviewed"},
    ])
    assert dedup["total_attachments"] == 5
    assert dedup["unique_count"] == 3
    assert len(dedup["within_case_duplicates"]) == 2


def test_admin_corrections_and_consumer_resolution_workflow(client_with_csrf):
    client, get_csrf, _app, _db, _up = client_with_csrf
    csrf = get_csrf()
    client.post("/api/auth/admin/setup", json={"uid": "adm_w", "name": "Adm", "email": "admw@fg.ai", "password": "AdminPass123!", "confirm": "AdminPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/register", json={"uid": "u_w", "name": "User", "email": "uw@fg.ai", "phone": "9876543210", "password": "UserPass123!", "confirm": "UserPass123!"}, headers=auth_headers(csrf))
    client.post("/api/admin/users/u_w/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_w", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    r = client.post("/api/consumer/cases", json={"product": "Bread", "description": "నేను బ్రెడ్ కొన్నాను."}, headers=auth_headers(csrf))
    cid = r.get_json()["case"]["id"]
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "adm_w", "password": "AdminPass123!", "role": "admin"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    t_res = client.post(
        f"/api/admin/cases/{cid}/translation",
        json={"human_translated_description": "I bought bread.", "notes": "Bilingual review"},
        headers=auth_headers(csrf),
    )
    assert t_res.status_code == 200
    assert CaseRepository.get_by_id(cid)["translation_status"] == "human_reviewed"

    client.post(
        f"/api/admin/cases/{cid}/resolution",
        json={"decision": "Recommend Refund Review", "reason": "Verified expired.", "refund_recommended": True},
        headers=auth_headers(csrf),
    )
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_w", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    rej = client.post(
        f"/api/consumer/cases/{cid}/resolution-response",
        json={"action": "Reject Resolution", "notes": "Need full replacement details."},
        headers=auth_headers(csrf),
    )
    assert rej.status_code == 200
    assert CaseRepository.get_by_id(cid)["status"] in {"Human Review", "Under Review"}
    assert CaseRepository.get_by_id(cid)["consumer_resolution_status"] == "Rejected"

    # Accept requires admin closure to become Resolved
    acc = client.post(
        f"/api/consumer/cases/{cid}/resolution-response",
        json={"action": "Accept Resolution", "notes": "Accepted."},
        headers=auth_headers(csrf),
    )
    assert acc.status_code == 200
    assert CaseRepository.get_by_id(cid)["status"] != "Resolved"


def test_multilingual_pdf_rendering_english_telugu_hindi():
    for lang, text in [
        ("en", "I bought FreshBake bread on 17-12-2026."),
        ("te", "నేను 17-12-2026 తేదీన ఫ్రెష్‌మార్ట్ సూపర్ మార్కెట్‌లో ఫ్రెష్‌బేక్ బ్రెడ్ కొనుగోలు చేశాను."),
        ("hi", "मैंने कल एक दुकान से दूध खरीदा था। पैकेट खोलने के बाद खराब गंध आ रही थी।"),
    ]:
        pdf_bytes = generate_case_pdf_report(
            {
                "id": 99, "tracking_id": "FG-2026-0099", "owner": "u1", "product": "Fresh Wheat Bread",
                "brand": "FreshBake", "category": "Bakery & Bread", "status": "Resolution Proposed",
                "risk": "Moderate", "risk_score": 40, "detected_language": lang,
                "translation_status": "human_reviewed", "description": text,
                "translated_description": "English working translation", "human_translated_description": "Verified English translation",
                "translation_reviewed_by": "admin", "created": "2026-12-18 06:36:54",
            },
            [{"id": 1, "name": "bread_invoice.pdf", "evidence_type": "pdf", "extraction_status": "Extracted", "verification_status": "Human Reviewed", "digest": "abc1234567890"}],
            [{"job_id": 1, "agent": "Language Agent", "status": "Completed", "duration_ms": 120, "model_used": "qwen2.5:1.5b", "result": "LLM Cross-Check (qwen2.5:1.5b): Clean."}],
            {"factors_json": "[]"},
            [{"decision": "Approve Resolution Recommendation", "reviewer_id": "admin", "refund_recommended": 1, "replacement_recommended": 0, "reason": "Approved", "created_at": "2026-12-18"}],
            [{"created_at": "2026-12-18", "new_status": "Resolution Proposed", "changed_by": "admin", "remarks": "Approved"}],
            include_admin_internal=False,
        )
        assert pdf_bytes.startswith(b"%PDF")
        reader = PdfReader(io.BytesIO(pdf_bytes))
        extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "FoodGuard AI" in extracted
        assert "FG-2026-0099" in extracted
        assert "qwen2.5:1.5b" not in extracted
        assert "&amp;" not in extracted


def test_fg2026_0004_cache_invalidation_role_reversal_counts_and_risk_40(client_with_csrf):
    from backend.config import Config
    from backend.models.database import transaction
    from backend.models.repositories import EvidenceRepository
    from backend.services.language_service import _detect_translation_hallucinations
    from backend.services.risk_service import compute_deterministic_risk
    from backend.services.summary_service import build_consumer_investigation_summary

    assert Config.EXTRACTOR_VERSION == "v3.1"

    # 1. Buyer/seller role reversal check
    telugu = (
        "నేను 17-12-2026 తేదీన చీరాలలోని ఫ్రెష్‌మార్ట్ సూపర్ మార్కెట్‌లో ఫ్రెష్‌బేక్ బ్రెడ్ ప్యాకెట్ కొనుగోలు చేశాను. "
        "ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది మరియు చెడు వాసన వచ్చింది. "
        "ప్యాకెట్‌పై గడువు తేదీ 12-12-2026 అని ఉంది. గడువు ముగిసిన బ్రెడ్‌ను నాకు విక్రయించారు."
    )
    warns = _detect_translation_hallucinations(telugu, "I sold it because of mold.", {"brand": "FreshBake"})
    assert any("reversed buyer/seller role" in w.lower() for w in warns)

    # 2. Risk recalculation without false mismatch penalty -> 40/100
    case_dict = {
        "product": "Fresh Wheat Bread", "brand": "FreshBake", "category": "Bakery & Bread",
        "description": telugu, "translated_description": "Mold and bad smell on bread; expired before purchase.",
        "symptoms": "None — Product was not consumed.",
    }
    evs = [
        {"id": 4, "name": "bread.jpg", "digest": "d4", "extraction_status": "No Readable Text"},
        {"id": 5, "name": "demo_bread_invoice.pdf", "digest": "d5", "extraction_status": "Extracted"},
        {"id": 6, "name": "demo_bread_label.png", "digest": "d6", "extraction_status": "Extracted"},
    ]
    risk = compute_deterministic_risk(
        case_dict, evs,
        expiry_eval={"status": "Expired Before Purchase", "evaluated_date": "2026-12-12", "expired_before_purchase": True},
        mismatches=[], duplicate_hits=0,
    )
    assert risk["score"] == 40
    assert risk["risk_level"] == "Moderate"

    # 3. 5 attachments -> 3 unique -> 2 redundant duplicates -> 2 unique readable documents + stale v2.0 re-parse
    client, get_csrf, _app, _db, _up = client_with_csrf
    csrf = get_csrf()
    client.post("/api/auth/admin/setup", json={"uid": "adm_fg", "name": "Adm", "email": "admfg@fg.ai", "password": "AdminPass123!", "confirm": "AdminPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    client.post("/api/auth/register", json={"uid": "u_fg", "name": "User", "email": "ufg@fg.ai", "phone": "9876543210", "password": "UserPass123!", "confirm": "UserPass123!"}, headers=auth_headers(csrf))
    client.post("/api/admin/users/u_fg/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "u_fg", "password": "UserPass123!"}, headers=auth_headers(csrf))
    csrf = get_csrf()
    cid = client.post(
        "/api/consumer/cases",
        json={"product": "Fresh Wheat Bread", "brand": "FreshBake", "batch_number": "BREAD001", "purchase_date": "2026-12-17", "expiry_date": "2026-12-12", "description": telugu},
        headers=auth_headers(csrf),
    ).get_json()["case"]["id"]

    inv_txt = "SAMPLE INVOICE — DEMO ONLY\nFreshMart Supermarket\nInvoice No: DEMO-001\nPurchase Date: 17-12-2026\nProduct Batch Qty Amount (INR)\nFreshBake Fresh Wheat Bread BREAD001 1 40.00\nTotal 40.00"
    lbl_txt = "SAMPLE - DEMO ONLY\nFreshBake\nFresh Wheat Bread\nBatch/ Lot:BREADo01\nExpiry Date: 12-12-2026"
    with transaction() as conn:
        for name, dig, st, txt, ver in [
            ("bread.jpg", "dig1", "No Readable Text", "", "v2.0"),
            ("demo_bread_invoice.pdf", "dig2", "Extracted", inv_txt, "v2.0"),
            ("demo_bread_label.png", "dig3", "Extracted", lbl_txt, "v2.0"),
            ("demo_bread_invoice.pdf", "dig2", "Extracted", inv_txt, "v2.0"),
            ("demo_bread_label.png", "dig3", "Extracted", lbl_txt, "v2.0"),
        ]:
            conn.execute(
                "INSERT INTO evidence (case_id, name, path, digest, evidence_type, extraction_status, extracted_text, extractor_version, extracted_metadata_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (cid, name, name, dig, "pdf" if name.endswith(".pdf") else "image", st, txt, ver, '{"invoice_analysis":{"fields":{"batch_number":"Qty"}}}'),
            )

    summary = build_consumer_investigation_summary(cid, lang="en")
    ev_ver = summary["evidence_verification"]
    assert ev_ver["total_attachments"] == 5
    assert ev_ver["unique_count"] == 3
    assert ev_ver["redundant_duplicates"] == 2
    assert ev_ver["unique_readable_documents"] == 2
    assert ev_ver["has_demo_fixture"] is True
    assert ev_ver["invoice"]["mismatch_count"] == 0

