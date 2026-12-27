"""Phase 17 & 18: Live Ollama verification script for Qwen2.5 1.5B, multilingual translations, and 11-stage agents."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.services.language_service import detect_language, translate_to_english
from backend.services.llm_service import generate_chat, get_ollama_health

TEST_COMPLAINTS = [
    (
        "Telugu",
        "నేను నిన్న ఒక షాపులో బ్రెడ్ కొనుగోలు చేశాను. ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది. దయచేసి ఈ సమస్యను పరిశీలించండి.",
    ),
    (
        "Hindi",
        "मैंने कल एक दुकान से दूध खरीदा था। पैकेट खोलने के बाद दूध से खराब गंध आ रही थी। कृपया इस शिकायत की जांच करें।",
    ),
    (
        "Telugu-English Code-Switched",
        "Nenu yesterday supermarket lo bread konnanu. Packet open chesaka fungus kanipinchindi. Please complaint resolve cheyandi.",
    ),
]


def main():
    health = get_ollama_health(force_refresh=True)
    print("OLLAMA HEALTH:", json.dumps(health, indent=2))
    if not health.get("ready"):
        raise SystemExit("Ollama is not ready. Complete Ollama setup and pull qwen2.5:1.5b first.")

    print("\n=== Phase 18: Multilingual Translation Evaluation ===")
    for label, text in TEST_COMPLAINTS:
        t0 = time.perf_counter()
        lang = detect_language(text)
        trans = translate_to_english(text, lang["language"])
        ms = round((time.perf_counter() - t0) * 1000, 1)
        print(f"\n[{label}] ({ms} ms)")
        print("  Detected:", lang)
        print("  Original:", trans["original_text"])
        print("  English :", trans["translated_text"])
        print("  Status  :", trans["translation_status"], "| Uncertainty:", trans["uncertainty"])

    print("\n=== Phase 21: Multilingual Assistant Chat Check ===")
    t0 = time.perf_counter()
    reply = generate_chat(
        "In 2 short sentences, advise a consumer who found visible mold on packaged bread. Do not diagnose illness.",
        num_predict=120,
    )
    print(f"Reply ({round((time.perf_counter() - t0) * 1000, 1)} ms): {reply}")


if __name__ == "__main__":
    main()
