"""Phase 22: Real hardware benchmark suite (CPU/RAM/GPU VRAM, OCR, PDF, Whisper, API, and live Ollama)."""
import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.services.extraction_service import _extract_image_ocr, _extract_pdf, transcribe_audio_file
from backend.services.llm_service import generate_chat, get_ollama_health

SAMPLE_DIR = ROOT / "sample_inputs"


def get_gpu_vram_mb():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
            encoding="utf-8",
            timeout=5,
        ).strip()
        used, total = [int(x.strip()) for x in out.split(",")]
        return {"used_mb": used, "total_mb": total}
    except Exception:
        return None


def main():
    proc = psutil.Process(os.getpid())
    results = {
        "hardware": {
            "ram_total_gb": round(psutil.virtual_memory().total / 1024**3, 2),
            "ram_available_gb": round(psutil.virtual_memory().available / 1024**3, 2),
            "cpu_count": psutil.cpu_count(),
            "gpu_vram": get_gpu_vram_mb(),
        },
        "benchmarks": {},
    }

    # 1. App import & migration startup time
    t0 = time.perf_counter()
    from backend.app import create_app
    app = create_app(start_worker=False)
    startup_ms = round((time.perf_counter() - t0) * 1000, 1)
    results["benchmarks"]["app_startup_ms"] = startup_ms

    # 2. API response times (test client)
    client = app.test_client()
    api_times = []
    for _ in range(5):
        ts = time.perf_counter()
        client.get("/api/health")
        api_times.append((time.perf_counter() - ts) * 1000)
    results["benchmarks"]["api_health_avg_ms"] = round(statistics.mean(api_times), 1)

    # 3. RapidOCR latency
    t0 = time.perf_counter()
    ocr_res = _extract_image_ocr(SAMPLE_DIR / "bread_label.png")
    results["benchmarks"]["ocr_bread_label_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    results["benchmarks"]["ocr_chars"] = len(ocr_res["text"])

    # 4. PyPDF extraction latency
    t0 = time.perf_counter()
    pdf_res = _extract_pdf(SAMPLE_DIR / "bread_invoice.pdf")
    results["benchmarks"]["pdf_bread_invoice_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    results["benchmarks"]["pdf_chars"] = len(pdf_res["text"])

    # 5. Faster-Whisper transcription latency
    t0 = time.perf_counter()
    wav_res = transcribe_audio_file(SAMPLE_DIR / "bread_voice.wav")
    results["benchmarks"]["whisper_bread_voice_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    results["benchmarks"]["whisper_chars"] = len(wav_res["text"])

    # 6. Ollama cold-start & warm inference (only if live)
    health = get_ollama_health(force_refresh=True)
    results["ollama_ready"] = health.get("ready", False)
    if health.get("ready"):
        t0 = time.perf_counter()
        _ = generate_chat("Reply with OK in one word.", num_predict=16)
        results["benchmarks"]["ollama_cold_ms"] = round((time.perf_counter() - t0) * 1000, 1)

        warm_latencies = []
        for _ in range(2):
            tw = time.perf_counter()
            _ = generate_chat("Summarize why expired food should not be sold, in one short sentence.", num_predict=64)
            warm_latencies.append((time.perf_counter() - tw) * 1000)
        results["benchmarks"]["ollama_warm_avg_ms"] = round(statistics.mean(warm_latencies), 1)

    results["peak_process_rss_mb"] = round(proc.memory_info().rss / 1024**2, 1)
    results["gpu_vram_after"] = get_gpu_vram_mb()

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
