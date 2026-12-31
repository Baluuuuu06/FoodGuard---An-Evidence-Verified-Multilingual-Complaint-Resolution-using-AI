"""Security utilities: magic-byte upload verification, path safety, CSV formula sanitization, prompt safety."""
import io
import re
from pathlib import Path
from typing import Tuple

from PIL import Image
from werkzeug.utils import secure_filename

from backend.config import Config

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
USER_ID_REGEX = re.compile(r"^[A-Za-z0-9_.-]{3,40}$")
PHONE_REGEX = re.compile(r"^[0-9]{10,15}$")


def safe_upload_path(filename: str) -> Path:
    base = Config.UPLOAD_DIR.resolve()
    target = (base / filename).resolve()
    if not target.is_relative_to(base):
        raise ValueError("Invalid file path traversal attempt.")
    return target


def sanitize_csv_cell(value) -> str:
    text = "" if value is None else str(value)
    stripped = text.lstrip(" \t\r\n")
    if text.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) or stripped.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def wrap_untrusted_data(label: str, text: str, max_len: int = 8000) -> str:
    """Wrap user or OCR text cleanly to defend against prompt injection."""
    cleaned = (text or "").replace("\x00", " ").strip()[:max_len]
    return f"<UNTRUSTED_{label.upper()}>\n{cleaned}\n</UNTRUSTED_{label.upper()}>"


def validate_upload_content(filename: str, data: bytes) -> Tuple[str, str, str]:
    """
    Validate both filename extension and actual binary magic bytes / structure.
    Returns (safe_name, mime_type, evidence_type).
    """
    clean_name = secure_filename(filename or "")
    if not clean_name:
        raise ValueError("Invalid or empty filename.")
    ext = Path(clean_name).suffix.lower()
    if ext not in Config.ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext}'.")
    if not data:
        raise ValueError("Uploaded file is empty.")
    if len(data) > Config.MAX_CONTENT_LENGTH:
        raise ValueError("Uploaded file exceeds maximum allowed size.")

    head = data[:64]

    if ext in {".jpg", ".jpeg", ".png", ".webp"}:
        if ext in {".jpg", ".jpeg"} and not head.startswith(b"\xff\xd8\xff"):
            raise ValueError("File content does not match JPEG signature.")
        if ext == ".png" and not head.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("File content does not match PNG signature.")
        if ext == ".webp" and not (head.startswith(b"RIFF") and b"WEBP" in head[:16]):
            raise ValueError("File content does not match WebP signature.")
        expected = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}[ext]
        try:
            with Image.open(io.BytesIO(data)) as img:
                if img.format != expected:
                    raise ValueError("Image format does not match extension.")
                img.verify()
        except Exception as exc:
            raise ValueError("Invalid or corrupted image file.") from exc
        mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else ("image/png" if ext == ".png" else "image/webp")
        return clean_name, mime, "image"

    if ext == ".pdf":
        if b"%PDF-" not in data[:1024]:
            raise ValueError("File content does not match PDF signature.")
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(data))
            _ = len(reader.pages)
        except Exception as exc:
            raise ValueError("Invalid or corrupted PDF file.") from exc
        return clean_name, "application/pdf", "pdf"

    if ext == ".wav":
        if not (head.startswith(b"RIFF") and b"WAVE" in head[:16]):
            raise ValueError("File content does not match WAV signature.")
        return clean_name, "audio/wav", "audio"

    if ext == ".mp3":
        if not (head.startswith(b"ID3") or (len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)):
            raise ValueError("File content does not match MP3 signature.")
        return clean_name, "audio/mpeg", "audio"

    if ext == ".m4a":
        if b"ftyp" not in head[:16]:
            raise ValueError("File content does not match M4A/MP4 audio signature.")
        return clean_name, "audio/mp4", "audio"

    if ext == ".ogg":
        if not head.startswith(b"OggS"):
            raise ValueError("File content does not match OGG signature.")
        return clean_name, "audio/ogg", "audio"

    if ext == ".webm":
        if not head.startswith(b"\x1a\x45\xdf\xa3"):
            raise ValueError("File content does not match WebM signature.")
        return clean_name, "audio/webm", "audio"

    raise ValueError("Unsupported file type.")
