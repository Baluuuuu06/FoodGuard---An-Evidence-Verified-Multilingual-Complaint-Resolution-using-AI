import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from backend.config import Config
from backend.models.database import get_connection, run_migrations
from backend.services.extraction_service import check_ocr_available, check_whisper_available
from backend.services.llm_service import get_ollama_health


def main():
    print("=== FoodGuard AI Environment & Dependency Check ===", flush=True)
    run_migrations(Config.DB_PATH)
    with get_connection(Config.DB_PATH) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
        print(f"PASS: SQLite database ready ({cnt} existing case records preserved).", flush=True)

    ocr = check_ocr_available()
    print(f"{'PASS' if ocr['available'] else 'FAIL'}: RapidOCR ({ocr})", flush=True)

    whisper = check_whisper_available()
    print(f"{'PASS' if whisper['available'] else 'FAIL'}: Faster-Whisper ({whisper})", flush=True)

    if not (ROOT / "frontend" / "dist" / "index.html").is_file():
        print("WARN: Frontend production build missing (frontend/dist/index.html). Run: cd frontend && npm run build", flush=True)
    else:
        print("PASS: Frontend production build present.", flush=True)

    ollama = get_ollama_health(force_refresh=True)
    if ollama.get("ready"):
        print(f"PASS: {ollama['status']}", flush=True)
    else:
        print(f"WARN: {ollama['status']}", flush=True)
        print("      Core complaint management works without Ollama; AI investigation uses fallback until Ollama is started.", flush=True)

    if not ocr["available"] or not whisper["available"]:
        raise SystemExit(1)
    print("CHECK COMPLETE.", flush=True)


if __name__ == "__main__":
    main()
