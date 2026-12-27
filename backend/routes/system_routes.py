"""System health, capabilities, and administrator diagnostics routes."""
import os
import platform
import shutil
from flask import Blueprint, jsonify, request

from backend.config import Config
from backend.middleware.auth import require_role
from backend.models.database import get_connection
from backend.services.extraction_service import check_ocr_available, check_whisper_available
from backend.services.llm_service import get_ollama_health
from backend.services.worker_service import worker_instance

system_bp = Blueprint("system", __name__, url_prefix="/api")


def _dir_size_bytes(path) -> int:
    total = 0
    if path.exists():
        for p in path.rglob("*"):
            if p.is_file():
                total += p.stat().st_size
    return total


@system_bp.get("/health")
def health_overview():
    force = request.args.get("refresh", "0") == "1"
    db_ok = False
    db_error = ""
    try:
        with get_connection() as conn:
            conn.execute("SELECT 1").fetchone()
            db_ok = True
    except Exception as exc:
        db_error = str(exc)

    ollama = get_ollama_health(force_refresh=force)
    ocr = check_ocr_available()
    whisper = check_whisper_available()
    worker = worker_instance.status()

    ai_state = ollama.get("ai_state", "offline")
    if worker.get("active_job_id") is not None:
        ai_state = "processing"

    return jsonify({
        "status": "ok" if db_ok else "degraded",
        "ai_state": ai_state,
        "version": Config.APP_VERSION,
        "database": {"connected": db_ok, "error": db_error},
        "ollama": ollama,
        "ocr": ocr,
        "speech": whisper,
        "worker": worker,
    })


@system_bp.get("/system/diagnostics")
@require_role("admin")
def admin_diagnostics():
    force = request.args.get("refresh", "0") == "1"
    ollama = get_ollama_health(force_refresh=force)
    ocr = check_ocr_available()
    whisper = check_whisper_available()
    worker = worker_instance.status()

    with get_connection() as conn:
        migrations = [dict(r) for r in conn.execute("SELECT * FROM schema_migrations ORDER BY version ASC").fetchall()]
        table_counts = {}
        for tbl in (
            "users", "cases", "evidence", "investigation_jobs", "logs",
            "risk_assessments", "resolutions", "case_escalations",
            "notifications", "knowledge", "feedback", "audit_logs",
        ):
            table_counts[tbl] = int(conn.execute(f"SELECT COUNT(*) AS c FROM {tbl}").fetchone()["c"])

    disk = shutil.disk_usage(str(Config.DB_PATH.parent))
    db_size = Config.DB_PATH.stat().st_size if Config.DB_PATH.is_file() else 0
    uploads_size = _dir_size_bytes(Config.UPLOAD_DIR)

    return jsonify({
        "app": {
            "name": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "environment": Config.ENV,
            "python_version": platform.python_version(),
            "platform": platform.platform(),
        },
        "database": {
            "engine": "SQLite (WAL mode, FK enforced)",
            "path": Config.DB_PATH.name,
            "size_bytes": db_size,
            "migrations": migrations,
            "table_counts": table_counts,
        },
        "storage": {
            "uploads_bytes": uploads_size,
            "disk_free_bytes": disk.free,
            "disk_total_bytes": disk.total,
        },
        "ai": {
            "ollama": ollama,
            "ocr": ocr,
            "speech": whisper,
            "worker": worker,
        },
        "configuration": {
            "ollama_host": Config.OLLAMA_URL,
            "ollama_model": Config.OLLAMA_MODEL,
            "ollama_vision_model": Config.OLLAMA_VISION_MODEL or "(not configured)",
            "ollama_num_ctx": Config.OLLAMA_NUM_CTX,
            "ollama_num_predict": Config.OLLAMA_NUM_PREDICT,
            "whisper_model": Config.WHISPER_MODEL,
            "max_upload_mb": Config.MAX_CONTENT_LENGTH // (1024 * 1024),
            "session_lifetime_minutes": Config.SESSION_LIFETIME_MINUTES,
            "duplicate_text_threshold": Config.DUPLICATE_TEXT_THRESHOLD,
            "duplicate_image_distance": Config.DUPLICATE_IMAGE_DISTANCE,
        },
    })
