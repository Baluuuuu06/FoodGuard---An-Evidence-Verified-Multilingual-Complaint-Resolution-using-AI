"""Evidence extraction, OCR, PDF invoice parsing, Whisper transcription, expiry, and duplicates tests."""
import datetime
import io
from pathlib import Path
from PIL import Image, ImageDraw

from backend.services.duplicate_service import analyze_duplicates
from backend.services.extraction_service import compute_dhash, hamming_distance_hex, _extract_image_ocr, _extract_pdf, transcribe_audio_file
from backend.services.parser_service import evaluate_expiry_status, extract_expiry_fields, extract_invoice_fields
from backend.services.risk_service import compute_deterministic_risk

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def test_expiry_formats_and_ambiguity():
    # ISO expired before purchase
    res = evaluate_expiry_status("2026-12-05", purchase_str="2026-12-09", reference_date=datetime.date(2026, 12, 13))
    assert res["status"] == "Expired Before Purchase"
    assert res["expired_before_purchase"] is True

    # DD/MM/YYYY unambiguous
    res2 = evaluate_expiry_status("25/12/2026", reference_date=datetime.date(2026, 12, 13))
    assert res2["evaluated_date"] == "2026-12-25"
    assert res2["ambiguous"] is False
    assert "Safety Not Guaranteed" in res2["status"]

    # Ambiguous DD/MM vs MM/DD (05/12/2026)
    res3 = evaluate_expiry_status("05/12/2026", reference_date=datetime.date(2026, 12, 13))
    assert res3["ambiguous"] is True

    # Missing date
    res4 = evaluate_expiry_status("")
    assert res4["status"] == "Uncertain / Missing Date"


def test_sample_labels_ocr_and_invoices():
    bread_label = SAMPLE_DIR / "bread_label.png"
    milk_label = SAMPLE_DIR / "milk_label.png"
    bread_inv = SAMPLE_DIR / "bread_invoice.pdf"
    biscuits_inv = SAMPLE_DIR / "biscuits_invoice.pdf"

    ocr_bread = _extract_image_ocr(bread_label)
    assert "bread" in ocr_bread["text"].lower()
    assert ocr_bread["metadata"]["expiry_fields"]["expiry_date"]["iso"] == "2026-12-05"

    ocr_milk = _extract_image_ocr(milk_label)
    assert "milk" in ocr_milk["text"].lower()

    pdf_bread = _extract_pdf(bread_inv, case_context={"product": "Sample Fresh Bread - 400g"})
    assert pdf_bread["status"] == "Extracted"
    assert pdf_bread["metadata"]["invoice_analysis"]["readable"] is True

    # Mismatch check: compare biscuits invoice against bread complaint
    inv_bisc = _extract_pdf(biscuits_inv, case_context={"product": "Sample Fresh Bread - 400g"})
    mismatches = inv_bisc["metadata"]["invoice_analysis"]["mismatches"]
    assert any(m["field"] == "product_name" for m in mismatches)


def test_perceptual_dhash_similarity(tmp_path):
    img1 = Image.new("RGB", (120, 80), "white")
    d = ImageDraw.Draw(img1)
    d.rectangle([10, 10, 100, 60], fill="darkgreen")
    p1 = tmp_path / "a.png"
    p2 = tmp_path / "b.jpg"
    img1.save(p1)
    img1.resize((118, 78)).save(p2, quality=85)

    h1 = compute_dhash(p1)
    h2 = compute_dhash(p2)
    assert h1 and h2
    assert hamming_distance_hex(h1, h2) <= 6


def test_voice_sample_transcription():
    voice_path = SAMPLE_DIR / "bread_voice.wav"
    res = transcribe_audio_file(voice_path)
    assert res["status"] == "Extracted"
    assert len(res["text"]) > 10


def test_scanned_pdf_ocr_fallback(tmp_path):
    """Verify PDF without selectable text falls back to RapidOCR on embedded page images."""
    from reportlab.pdfgen import canvas
    img_path = SAMPLE_DIR / "milk_label.png"
    pdf_path = tmp_path / "scanned_milk.pdf"
    c = canvas.Canvas(str(pdf_path))
    c.drawImage(str(img_path), 40, 400, width=400, height=250)
    c.save()

    res = _extract_pdf(pdf_path)
    assert res["status"] == "Extracted"
    assert res["metadata"]["scanned_ocr_fallback"] is True
    assert "milk" in res["text"].lower()


def test_deterministic_risk_scoring():
    case_mod = {
        "description": "Found visible mold and foul smell, caused vomiting",
        "symptoms": "vomiting",
        "category": "Dairy & Milk",
    }
    expiry = {"expired_before_purchase": True, "evaluated_date": "2026-12-05"}
    risk_high = compute_deterministic_risk(case_mod, [{"extraction_status": "Extracted"}], expiry_eval=expiry)
    assert risk_high["risk_level"] == "High"
    assert risk_high["score"] >= 50

    case_crit = {
        "description": "Found visible mold and foul smell, hospitalized after consumption",
        "symptoms": "hospitalized",
        "category": "Dairy & Milk",
    }
    risk_crit = compute_deterministic_risk(case_crit, [{"extraction_status": "Extracted"}], expiry_eval=expiry)
    assert risk_crit["risk_level"] == "Critical"
    assert risk_crit["requires_urgent_review"] is True
    assert risk_crit["score"] >= 75
