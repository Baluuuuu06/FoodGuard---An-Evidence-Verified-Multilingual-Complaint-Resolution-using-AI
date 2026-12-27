"""Centralized environment-driven configuration for FoodGuard AI."""
import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _resolve_path(raw: str, default_name: str) -> Path:
    p = Path(raw) if raw else Path(default_name)
    return p if p.is_absolute() else (BASE_DIR / p)


class Config:
    APP_NAME = "FoodGuard AI"
    APP_TITLE = "Evidence-Verified Multilingual Complaint Resolution Using AI"
    APP_VERSION = "2.0.0"

    ENV = os.getenv("FOODGUARD_ENV", "development")
    HOST = os.getenv("FOODGUARD_HOST", "127.0.0.1")
    PORT = int(os.getenv("FOODGUARD_PORT", "5000"))

    DB_PATH = _resolve_path(os.getenv("FOODGUARD_DB_PATH", "foodguard.db"), "foodguard.db")
    UPLOAD_DIR = _resolve_path(os.getenv("FOODGUARD_UPLOAD_DIR", "uploads"), "uploads")
    SAMPLE_INPUTS_DIR = BASE_DIR / "sample_inputs"
    FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

    MAX_CONTENT_LENGTH = int(os.getenv("FOODGUARD_MAX_UPLOAD_MB", "25")) * 1024 * 1024
    SESSION_LIFETIME_MINUTES = int(os.getenv("FOODGUARD_SESSION_LIFETIME_MINUTES", "480"))

    @staticmethod
    def get_secret_key() -> str:
        env_key = os.getenv("FOODGUARD_SECRET_KEY", "").strip()
        if env_key and env_key != "change-this-to-a-random-64-char-hex-secret":
            return env_key
        key_file = BASE_DIR / "secret.key"
        if key_file.exists():
            content = key_file.read_text(encoding="utf-8").strip()
            if content:
                return content
        generated = secrets.token_hex(32)
        key_file.write_text(generated, encoding="utf-8")
        return generated

    # Optional env-based first-time admin bootstrap (no hardcoded default password in source)
    ADMIN_BOOTSTRAP_ID = os.getenv("FOODGUARD_ADMIN_ID", "").strip()
    ADMIN_BOOTSTRAP_NAME = os.getenv("FOODGUARD_ADMIN_NAME", "FoodGuard Administrator").strip()
    ADMIN_BOOTSTRAP_EMAIL = os.getenv("FOODGUARD_ADMIN_EMAIL", "admin@foodguard.local").strip()
    ADMIN_BOOTSTRAP_PASSWORD = os.getenv("FOODGUARD_ADMIN_PASSWORD", "").strip()

    # Ollama settings
    OLLAMA_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
    OLLAMA_VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "").strip()
    OLLAMA_CONNECT_TIMEOUT = int(os.getenv("OLLAMA_CONNECT_TIMEOUT", "3"))
    OLLAMA_GENERATE_TIMEOUT = int(os.getenv("OLLAMA_GENERATE_TIMEOUT", "180"))
    OLLAMA_HEALTH_CACHE_SECONDS = int(os.getenv("OLLAMA_HEALTH_CACHE_SECONDS", "30"))
    OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", "4096"))
    OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", "512"))
    OLLAMA_USE_GPU = os.getenv("OLLAMA_USE_GPU", "auto")

    # Speech recognition
    WHISPER_MODEL = os.getenv("WHISPER_MODEL", "tiny")
    WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
    WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

    # Worker & Security limits
    WORKER_POLL_SECONDS = float(os.getenv("FOODGUARD_WORKER_POLL_SECONDS", "1.5"))
    MAX_CONCURRENT_JOBS = int(os.getenv("FOODGUARD_MAX_CONCURRENT_JOBS", "1"))
    LOGIN_RATE_LIMIT = int(os.getenv("FOODGUARD_LOGIN_RATE_LIMIT", "8"))
    LOGIN_WINDOW_SECONDS = int(os.getenv("FOODGUARD_LOGIN_WINDOW_SECONDS", "300"))
    DUPLICATE_TEXT_THRESHOLD = float(os.getenv("FOODGUARD_DUPLICATE_TEXT_THRESHOLD", "0.65"))
    DUPLICATE_IMAGE_DISTANCE = int(os.getenv("FOODGUARD_DUPLICATE_IMAGE_DISTANCE", "8"))
    RISK_THRESHOLD_MODERATE = int(os.getenv("FOODGUARD_RISK_MODERATE", "25"))
    RISK_THRESHOLD_HIGH = int(os.getenv("FOODGUARD_RISK_HIGH", "50"))
    RISK_THRESHOLD_CRITICAL = int(os.getenv("FOODGUARD_RISK_CRITICAL", "75"))
    EXTRACTOR_VERSION = "v3.1"

    ALLOWED_EXTENSIONS = {
        ".jpg", ".jpeg", ".png", ".webp", ".pdf", ".wav", ".mp3", ".m4a", ".ogg", ".webm"
    }
