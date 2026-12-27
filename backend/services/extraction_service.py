"""Unified evidence extraction service with SHA-256 caching, scanned PDF OCR fallback, and perceptual hashing."""
import hashlib
import io
import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from PIL import Image

from backend.config import Config
from backend.models.repositories import EvidenceRepository
from backend.services.parser_service import classify_document_type, extract_expiry_fields, extract_invoice_fields

logger = logging.getLogger(__name__)

_OCR_LOCK = threading.Lock()
_WHISPER_LOCK = threading.Lock()
_OCR_ENGINE = None
_WHISPER_MODEL = None


def _set_thread_env():
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ.setdefault(key, "1")


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_dhash(image_or_path: Any, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) hex string for perceptual image similarity."""
    try:
        if isinstance(image_or_path, (str, Path)):
            img = Image.open(image_or_path)
        else:
            img = image_or_path
        gray = img.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.LANCZOS)
        pixels = list(gray.get_flattened_data()) if hasattr(gray, "get_flattened_data") else list(gray.getdata())
        bits = []
        for row in range(hash_size):
            row_start = row * (hash_size + 1)
            for col in range(hash_size):
                bits.append("1" if pixels[row_start + col] > pixels[row_start + col + 1] else "0")
        return f"{int(''.join(bits), 2):016x}"
    except Exception:
        return ""


def hamming_distance_hex(h1: str, h2: str) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 64
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def _get_ocr():
    global _OCR_ENGINE
    with _OCR_LOCK:
        if _OCR_ENGINE is None:
            _set_thread_env()
            from rapidocr_onnxruntime import RapidOCR
            _OCR_ENGINE = RapidOCR()
        return _OCR_ENGINE


def _get_whisper():
    global _WHISPER_MODEL
    with _WHISPER_LOCK:
        if _WHISPER_MODEL is None:
            _set_thread_env()
            from faster_whisper import WhisperModel
            _WHISPER_MODEL = WhisperModel(
                Config.WHISPER_MODEL,
                device=Config.WHISPER_DEVICE,
                compute_type=Config.WHISPER_COMPUTE_TYPE,
                cpu_threads=2,
            )
        return _WHISPER_MODEL


def check_ocr_available() -> Dict[str, Any]:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return {"available": True, "engine": "rapidocr-onnxruntime"}
    except Exception as exc:
        return {"available": False, "engine": "rapidocr-onnxruntime", "error": str(exc)}


def check_whisper_available() -> Dict[str, Any]:
    try:
        import faster_whisper  # noqa: F401
        return {"available": True, "engine": f"faster-whisper ({Config.WHISPER_MODEL})"}
    except Exception as exc:
        return {"available": False, "engine": "faster-whisper", "error": str(exc)}


def _extract_image_ocr(file_path: Path) -> Dict[str, Any]:
    ocr = _get_ocr()
    result, _ = ocr(str(file_path))
    lines = [str(item[1]).strip() for item in (result or []) if len(item) >= 2 and str(item[1]).strip()]
    text = "\n".join(lines)[:12000]
    dhash = compute_dhash(file_path)
    with Image.open(file_path) as im:
        width, height = im.size
        img_format = im.format or file_path.suffix.lstrip(".").upper()
    expiry_info = extract_expiry_fields(text)
    doc_class = classify_document_type(text, file_path.name, evidence_type="image")
    return {
        "text": text,
        "perceptual_hash": dhash,
        "metadata": {
            "width": width,
            "height": height,
            "format": img_format,
            "ocr_line_count": len(lines),
            "document_classification": doc_class,
            "expiry_fields": expiry_info,
        },
        "status": "Extracted" if text else "No Readable Text",
    }


def _extract_pdf(file_path: Path, case_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    page_texts: List[str] = []
    for page in reader.pages:
        page_texts.append((page.extract_text() or "").strip())
    text = "\n".join(t for t in page_texts if t).strip()[:12000]
    scanned_fallback_used = False

    # Scanned PDF OCR fallback: inspect embedded page images if extract_text() yielded nothing
    if not text:
        ocr_lines: List[str] = []
        try:
            ocr = _get_ocr()
            for page in reader.pages[:5]:
                for img_obj in getattr(page, "images", []):
                    try:
                        with Image.open(io.BytesIO(img_obj.data)) as pil_img:
                            import numpy as np
                            res, _ = ocr(np.array(pil_img.convert("RGB")))
                            for item in (res or []):
                                if len(item) >= 2 and str(item[1]).strip():
                                    ocr_lines.append(str(item[1]).strip())
                    except Exception:
                        continue
            if ocr_lines:
                text = "\n".join(ocr_lines)[:12000]
                scanned_fallback_used = True
        except Exception as exc:
            logger.warning("Scanned PDF OCR fallback failed for %s: %s", file_path.name, exc)

    doc_class = classify_document_type(text, file_path.name, evidence_type="pdf")
    # Never extract purchase metadata / invoice numbers from unrelated FoodGuard investigation reports
    invoice_info = (
        None
        if doc_class["doc_type"] == "investigation_report"
        else extract_invoice_fields(text, case_context=case_context)
    )
    expiry_info = {} if doc_class["doc_type"] == "investigation_report" else extract_expiry_fields(text)
    return {
        "text": text,
        "perceptual_hash": "",
        "metadata": {
            "page_count": len(reader.pages),
            "scanned_ocr_fallback": scanned_fallback_used,
            "document_classification": doc_class,
            "invoice_analysis": invoice_info,
            "expiry_fields": expiry_info,
        },
        "status": "Wrong Document Type" if doc_class["doc_type"] == "investigation_report" else ("Extracted" if text else "No Readable Text"),
    }


def transcribe_audio_file(file_path: Path, language_hint: Optional[str] = None) -> Dict[str, Any]:
    """Transcribe audio cleanly using Faster-Whisper without fabricating output on errors."""
    model = _get_whisper()
    lang_arg = language_hint if language_hint in {"en", "te", "hi"} else None
    segments, info = model.transcribe(str(file_path), language=lang_arg, beam_size=3)
    seg_list = []
    texts = []
    for seg in segments:
        t = (seg.text or "").strip()
        if t:
            texts.append(t)
            seg_list.append({"start": round(seg.start, 2), "end": round(seg.end, 2), "text": t})
    full_text = " ".join(texts).strip()[:12000]
    detected_lang = getattr(info, "language", None) or "unknown"
    lang_prob = round(float(getattr(info, "language_probability", 0.0) or 0.0), 3)
    duration = round(float(getattr(info, "duration", 0.0) or 0.0), 2)
    return {
        "text": full_text,
        "perceptual_hash": "",
        "metadata": {
            "detected_language": detected_lang,
            "language_probability": lang_prob,
            "duration_seconds": duration,
            "segment_count": len(seg_list),
            "segments": seg_list[:50],
            "whisper_model": Config.WHISPER_MODEL,
        },
        "status": "Extracted" if full_text else "No Readable Text",
    }


def extract_evidence_record(
    evidence_row: Dict[str, Any],
    case_context: Optional[Dict[str, Any]] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Extract text and structured metadata for a DB evidence row, using SHA-256 cache."""
    file_path = Config.UPLOAD_DIR / evidence_row["path"]
    if not file_path.is_file():
        EvidenceRepository.update_extraction(
            evidence_row["id"],
            "Extraction Failed",
            "",
            {"error": "File missing on disk"},
            Config.EXTRACTOR_VERSION,
        )
        return {"status": "Extraction Failed", "text": "", "metadata": {"error": "File missing on disk"}}

    # Verify SHA-256 integrity on read
    actual_digest = compute_sha256(file_path)
    integrity_ok = actual_digest == evidence_row.get("digest")

    if not force_refresh:
        cached = EvidenceRepository.get_cached_extraction(actual_digest, Config.EXTRACTOR_VERSION)
        if cached:
            meta = json.loads(cached.get("metadata_json") or "{}")
            meta["integrity_verified"] = integrity_ok
            meta["cache_hit"] = True
            meta["extractor_version"] = Config.EXTRACTOR_VERSION
            if "document_classification" not in meta:
                meta["document_classification"] = classify_document_type(
                    cached.get("extracted_text") or "", evidence_row.get("name", ""), evidence_row["evidence_type"]
                )
            doc_type = (meta.get("document_classification") or {}).get("doc_type")
            if doc_type == "investigation_report":
                meta["invoice_analysis"] = None
                meta["expiry_fields"] = {}
                status = "Wrong Document Type"
            else:
                if evidence_row["evidence_type"] in {"image", "pdf"} and cached.get("extracted_text"):
                    meta["expiry_fields"] = extract_expiry_fields(cached["extracted_text"])
                if evidence_row["evidence_type"] == "pdf" and case_context:
                    meta["invoice_analysis"] = extract_invoice_fields(cached["extracted_text"], case_context)
                status = "Extracted" if cached["extracted_text"] else "No Readable Text"
            EvidenceRepository.update_extraction(
                evidence_row["id"],
                status,
                cached["extracted_text"],
                meta,
                Config.EXTRACTOR_VERSION,
                cached.get("perceptual_hash") or "",
            )
            return {
                "status": status,
                "text": cached["extracted_text"],
                "metadata": meta,
                "perceptual_hash": cached.get("perceptual_hash") or "",
                "integrity_ok": integrity_ok,
            }

    ext = file_path.suffix.lower()
    try:
        if ext == ".pdf":
            res = _extract_pdf(file_path, case_context=case_context)
        elif ext in {".wav", ".mp3", ".m4a", ".ogg", ".webm"}:
            res = transcribe_audio_file(file_path)
        elif ext in {".jpg", ".jpeg", ".png", ".webp"}:
            res = _extract_image_ocr(file_path)
        else:
            res = {"text": "", "perceptual_hash": "", "metadata": {}, "status": "Requires Manual Review"}

        res["metadata"]["integrity_verified"] = integrity_ok
        res["metadata"]["cache_hit"] = False

        EvidenceRepository.save_cached_extraction(
            actual_digest,
            Config.EXTRACTOR_VERSION,
            evidence_row.get("mime_type", ""),
            res["text"],
            res["metadata"],
            res.get("perceptual_hash", ""),
        )
        EvidenceRepository.update_extraction(
            evidence_row["id"],
            res["status"],
            res["text"],
            res["metadata"],
            Config.EXTRACTOR_VERSION,
            res.get("perceptual_hash", ""),
        )
        return {
            "status": res["status"],
            "text": res["text"],
            "metadata": res["metadata"],
            "perceptual_hash": res.get("perceptual_hash", ""),
            "integrity_ok": integrity_ok,
        }
    except Exception as exc:
        err_meta = {"error": str(exc)[:300], "integrity_verified": integrity_ok}
        EvidenceRepository.update_extraction(
            evidence_row["id"],
            "Extraction Failed",
            "",
            err_meta,
            Config.EXTRACTOR_VERSION,
        )
        return {
            "status": "Extraction Failed",
            "text": "",
            "metadata": err_meta,
            "perceptual_hash": "",
            "integrity_ok": integrity_ok,
        }
