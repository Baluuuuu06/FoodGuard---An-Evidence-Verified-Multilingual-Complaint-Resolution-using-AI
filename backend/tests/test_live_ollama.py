"""Phase 17, 18 & 21: Live Ollama (qwen2.5:1.5b) integration tests.
Clearly separated from mocked unit tests; requires live Ollama with qwen2.5:1.5b.
"""
import io
import json
from pathlib import Path
import pytest

from backend.services.language_service import detect_language, translate_to_english
from backend.services.llm_service import generate_chat, generate_structured_json, get_ollama_health
from backend.services.worker_service import worker_instance
from backend.tests.conftest import auth_headers

SAMPLE_DIR = Path(__file__).resolve().parent.parent.parent / "sample_inputs"


def _require_live_ollama():
    health = get_ollama_health(force_refresh=True)
    if not health.get("ready"):
        pytest.skip(f"Live Ollama qwen2.5:1.5b not ready: {health.get('status')}")
    return health


def test_live_ollama_health_and_basic_inference():
    health = _require_live_ollama()
    assert health["ai_state"] == "online"
    ans = generate_chat("Reply with a single short sentence explaining why expired milk should not be consumed.", num_predict=80)
    assert len(ans.strip()) >= 10


def test_live_ollama_multilingual_translations():
    _require_live_ollama()

    te_text = "నేను నిన్న ఒక షాపులో బ్రెడ్ కొనుగోలు చేశాను. ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది. దయచేసి ఈ సమస్యను పరిశీలించండి."
    hi_text = "मैंने कल एक दुकान से दूध खरीदा था। पैकेट खोलने के बाद दूध से खराब गंध आ रही थी। कृपया इस शिकायत की जांच करें।"
    cs_text = "Nenu yesterday supermarket lo bread konnanu. Packet open chesaka fungus kanipinchindi. Please complaint resolve cheyandi."

    for expected_lang, text in [("te", te_text), ("hi", hi_text), ("te", cs_text)]:
        lang = detect_language(text)
        assert lang["language"] == expected_lang
        res = translate_to_english(text, lang["language"])
        assert res["original_text"] == text
        assert res["translation_status"] in {"completed", "uncertain"}
        assert len(res["translated_text"]) > 10


def test_live_ollama_json_validation_and_11_stage_investigation(client_with_csrf):
    _require_live_ollama()
    client, get_csrf, app, _db, _up = client_with_csrf

    # Invalid/malformed prompt resilience check + real structured JSON
    parsed, retries, err = generate_structured_json(
        'Return JSON with keys: recommendation, rationale, uncertainty for an expired bread packet complaint.',
        required_keys=["recommendation", "rationale", "uncertainty"],
        max_retries=2,
    )
    assert parsed is not None, f"Live Ollama failed structured JSON: {err}"
    assert "recommendation" in parsed

    # End-to-end live investigation on Telugu complaint + bread evidence
    csrf = get_csrf()
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "adm_live", "name": "Live Admin", "email": "admlive@sacet.ac.in", "password": "AdminLivePass!2026", "confirm": "AdminLivePass!2026"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.post(
        "/api/auth/register",
        json={"uid": "cons_live", "name": "Live Consumer", "email": "conslive@sacet.ac.in", "phone": "9876543210", "password": "ConsLivePass!2026", "confirm": "ConsLivePass!2026"},
        headers=auth_headers(csrf),
    )
    client.post("/api/admin/users/cons_live/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    client.post("/api/auth/login", json={"uid": "cons_live", "password": "ConsLivePass!2026"}, headers=auth_headers(csrf))
    csrf = get_csrf()

    sub = client.post(
        "/api/consumer/cases",
        data={
            "product": "Sample Fresh Bread - 400g",
            "category": "Bakery & Bread",
            "batch_number": "BREAD001",
            "purchase_date": "2026-12-09",
            "expiry_date": "2026-12-05",
            "description": "నేను నిన్న ఒక షాపులో బ్రెడ్ కొనుగోలు చేశాను. ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది.",
            "symptoms": "stomach pain",
            "evidence": [
                (io.BytesIO((SAMPLE_DIR / "bread_label.png").read_bytes()), "bread_label.png"),
                (io.BytesIO((SAMPLE_DIR / "bread_invoice.pdf").read_bytes()), "bread_invoice.pdf"),
            ],
        },
        headers=auth_headers(csrf),
        content_type="multipart/form-data",
    )
    assert sub.status_code == 201
    cid = sub.get_json()["case"]["id"]

    # Live streaming assistant chat check
    stream_resp = client.post(
        "/api/assistant/chat/stream",
        json={"message": "What evidence should I preserve for this expired bread complaint?", "case_id": cid},
        headers=auth_headers(csrf),
    )
    assert stream_resp.status_code == 200
    assert b"qwen2.5:1.5b" in stream_resp.data

    # Admin checks investigation queue (auto-queued upon submission) and runs live 11-stage investigation
    adm = app.test_client()
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    adm.post("/api/auth/login", json={"uid": "adm_live", "password": "AdminLivePass!2026"}, headers=auth_headers(ac))
    ac = adm.get("/api/auth/session").get_json()["csrfToken"]
    q = adm.post(f"/api/admin/cases/{cid}/investigate", json={}, headers=auth_headers(ac))
    assert q.status_code in {200, 202}

    job = worker_instance._claim_next_job()
    assert job is not None
    worker_instance._process_job(job)

    ws = adm.get(f"/api/admin/cases/{cid}/investigation").get_json()
    assert ws["case"]["status"] == "Human Review"
    assert len(ws["agent_logs"]) == 11
    modes = {lg["structured"].get("execution_mode") for lg in ws["agent_logs"]}
    assert "live_llm" in modes
    assert "deterministic" in modes
