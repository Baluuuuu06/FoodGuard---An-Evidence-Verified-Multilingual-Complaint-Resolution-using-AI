"""Phase 19: Comprehensive real and synthetic food evidence fixture tests."""
import io
import math
import struct
import wave
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

from backend.services.duplicate_service import analyze_duplicates
from backend.services.extraction_service import _extract_image_ocr, _extract_pdf, transcribe_audio_file
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def _make_wav_tone(path: Path, seconds: float = 1.0):
    """Create a synthetic silent/tone WAV audio fixture to test Whisper non-fabrication."""
    sr = 16000
    n_samples = int(sr * seconds)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = b"".join(struct.pack("<h", int(400 * math.sin(2 * math.pi * 440 * i / sr))) for i in range(n_samples))
        wf.writeframes(frames)


def test_all_evidence_fixture_types(client_with_csrf, tmp_path):
    client, get_csrf, app, _db, _up = client_with_csrf

    # Non-expired label (juice_label.png -> 2027-02-20)
    juice = _extract_image_ocr(SAMPLE_DIR / "juice_label.png")
    assert juice["status"] == "Extracted"
    assert juice["metadata"]["expiry_fields"]["expiry_date"]["iso"] == "2027-02-20"

    # Unrelated synthetic image (blue circle, no text)
    unrelated = tmp_path / "synthetic_unrelated.png"
    im_u = Image.new("RGB", (320, 200), "white")
    ImageDraw.Draw(im_u).ellipse([60, 40, 260, 160], fill="navy")
    im_u.save(unrelated)
    res_u = _extract_image_ocr(unrelated)
    assert res_u["status"] == "No Readable Text"

    # Synthetic damaged packaging & visible mold-like label image
    mold_img = tmp_path / "synthetic_mold_pack.png"
    im_m = Image.new("RGB", (480, 220), "white")
    d = ImageDraw.Draw(im_m)
    d.text((20, 20), "SYNTHETIC DAMAGED PACK", fill="black")
    d.text((20, 60), "Batch: PACK999", fill="black")
    d.ellipse([280, 90, 380, 170], fill="olive")
    im_m.save(mold_img)
    res_m = _extract_image_ocr(mold_img)
    assert res_m["status"] == "Extracted"
    assert "pack999" in res_m["text"].lower().replace(" ", "")

    # Non-speech synthetic tone WAV -> Faster-Whisper must NOT fabricate complaint speech
    tone_wav = tmp_path / "synthetic_tone.wav"
    _make_wav_tone(tone_wav, 1.0)
    res_wav = transcribe_audio_file(tone_wav)
    assert res_wav["status"] in {"No Readable Text", "Extracted"}
    assert "bread" not in res_wav["text"].lower()

    # Exact duplicate + modified near-duplicate detection across two cases
    csrf = get_csrf()
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "adm_ev", "name": "Adm Ev", "email": "admev@sacet.ac.in", "password": "AdminEvPass!2026", "confirm": "AdminEvPass!2026"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.post(
        "/api/auth/register",
        json={"uid": "cons_ev", "name": "Cons Ev", "email": "consev@sacet.ac.in", "phone": "9876543210", "password": "ConsEvPass!2026", "confirm": "ConsEvPass!2026"},
        headers=auth_headers(csrf),
    )
    client.post("/api/admin/users/cons_ev/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "cons_ev", "password": "ConsEvPass!2026"}, headers=auth_headers(csrf))
    csrf = get_csrf()

    bread_bytes = (SAMPLE_DIR / "bread_label.png").read_bytes()
    # Modified duplicate: resize & save as JPEG
    mod_buf = io.BytesIO()
    Image.open(SAMPLE_DIR / "bread_label.png").resize((600, 380)).save(mod_buf, format="JPEG", quality=80)
    mod_bytes = mod_buf.getvalue()

    r1 = client.post(
        "/api/consumer/cases",
        data={"product": "Bread Case A", "description": "Mold on bread", "evidence": (io.BytesIO(bread_bytes), "bread_label.png")},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    r2 = client.post(
        "/api/consumer/cases",
        data={"product": "Bread Case B", "description": "Mold on bread", "evidence": [
            (io.BytesIO(bread_bytes), "bread_label_dup.png"),
            (io.BytesIO(mod_bytes), "bread_label_mod.jpg"),
        ]},
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert r1.status_code == 201 and r2.status_code == 201

    dup = analyze_duplicates()
    assert len(dup["exact_matches"]) >= 1
    assert len(dup["perceptual_matches"]) >= 1
    assert len(dup["text_matches"]) >= 1
