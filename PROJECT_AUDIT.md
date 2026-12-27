# FoodGuard AI — Existing Project Audit (`PROJECT_AUDIT.md`)

**Audit Date:** 2026-12-13  
**Workspace:** `c:\major project\FoodGuard_Qwen_Ollama_Working`  
**Project Title:** Evidence-Verified Multilingual Complaint Resolution Using AI  

---

## 1. Executive Summary

The existing FoodGuard AI codebase is a minimal single-file Flask prototype (`app.py`, 130 lines) backed by SQLite (`foodguard.db`), Jinja2 HTML templates (15 consumer templates + 15 admin templates + `home.html`), a synchronous subprocess extractor (`extract_worker.py`), and a local Ollama client (`local_model.py`). While the core routing skeleton, basic complaint creation, SHA-256 evidence hashing, and prompt-injection-aware Ollama prompt wrapper are present, the system has critical security gaps, blocking synchronous AI execution, incomplete module implementations across both portals, no background job queue, no PDF reporting, no multilingual UI/pipeline, and an outdated static UI.

A complete pre-upgrade backup was created at `backups/pre_upgrade/` before modifying any source or database files.

---

## 2. Environment & Hardware Inventory (Observed)

| Component | Observed Value | Notes |
|---|---|---|
| OS | Windows (64-bit) | Target deployment environment |
| Python | Python 3.10.0 (`python.exe`) | `py -3.11` required by `setup.bat` is **not** installed (`No installed Pythons found!` from `py --list`) |
| Node.js / npm | `v20.19.4` / `11.4.2` | Ready for Vite + React + Tailwind frontend build |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB VRAM, 3272 MiB free) | Suitable for accelerated inference if CUDA/Ollama GPU is available |
| System RAM | 7.34 GiB total (~750 MiB free during inspection) | Strict memory discipline required: never load multiple large models concurrently |
| Disk Free (C:) | ~67.9 GiB free | Sufficient for dependencies and builds |
| Ollama | Not installed / not on PATH on current host | Live Ollama inference tests cannot run until Ollama + `qwen2.5:1.5b` are installed on the host |
| Python Extraction Packages | `pypdf`, `rapidocr-onnxruntime`, `faster-whisper`, `pytest` not installed in global Python | Need isolated `.venv` installation |

---

## 3. Existing Database Inspection (`foodguard.db`)

Current tables and preserved records:

1. **`users`** (2 rows):
   - `santoshi` (`trinnovatesoftware@gmail.com`, `9492636712`, `Active`, `scrypt` password hash)
   - `23F01A05D9` (`ravi@gmail.com`, `9999999999`, `Active`, `scrypt` password hash)
2. **`cases`** (3 rows):
   - `#1`: `santoshi` — `Sample Fresh Bread – 400g` (`Submitted`, `Unassessed`)
   - `#2`: `santoshi` — `Sample Fresh Bread – 400g` (`Submitted`, `Unassessed`, `feedback="Please investigate my attached voice complaint."`)
   - `#3`: `23F01A05D9` — `burger` — `"fungus"` (`Submitted`, `Unassessed`)
3. **`evidence`** (4 rows, files present in `uploads/`):
   - `id=1`, `case_id=1`, `bread_invoice_1.pdf` (`4ec2ff6b8a3d80b0f48fb3c7f9310a12.pdf`, SHA-256 `8476de82...`)
   - `id=2`, `case_id=2`, `bread_voice.wav` (`76f70694b0ed37df66be2ddeb625d9d3.wav`, SHA-256 `82947563...`)
   - `id=3`, `case_id=2`, `bread_label.png` (`0de89afe2d507684de8b13495995bf93.png`, SHA-256 `1a17f45b...`)
   - `id=4`, `case_id=3`, `1000120223.jpg` (`abca84d06a867054009a9ffc43873f27.jpg`, SHA-256 `4e5b81ac...`)
4. **`logs`** (0 rows)
5. **`knowledge`** (1 row): default prototype disclaimer text.

---

## 4. Detailed Findings by Category

### 4.1 Security Vulnerabilities
1. **Hardcoded Admin Credentials (`app.py:14, 75`)**: `ADMIN = 'sacetcsestudent'` is hardcoded as both username and password (`secrets.compare_digest(pw.strip(), ADMIN)`). Anyone inspecting source or `README.txt` has full admin access, and password rotation via UI is impossible.
2. **Restricted Email Domain (`app.py:70`, `home.html`)**: Registration enforces `@gmail.com` regex, blocking institutional, corporate, and other valid email providers.
3. **No Brute-Force / Rate Limiting**: Login endpoints accept unlimited attempts.
4. **No Session Expiration**: Sessions never expire (`PERMANENT_SESSION_LIFETIME` unset), and session ID rotation/cookie flags need tightening.
5. **Extension-Only Upload Validation (`app.py:42-43`)**: `save()` validates only `Path(name).suffix.lower()`, allowing spoofed payloads (e.g., HTML/EXE renamed to `.png` or `.pdf`).
6. **No Authenticated Evidence View/Download Route**: Files in `uploads/` have no controller route for authorized preview/download.
7. **Incomplete Account State Machine (`app.py:98`)**: Only `Active`, `Pending`, `Rejected` exist; `Suspended` is unsupported, and there is no password change or admin-assisted reset workflow.
8. **Missing Audit Logging**: Admin user activations, case status updates, escalations, and knowledge base modifications are unlogged.
9. **Incomplete CSV Injection Protection (`app.py:128`)**: Only prefixes `=`, `+`, `-`, `@`; misses `\t` and `\r` (and leading whitespace variants).

### 4.2 Architecture & Database Limitations
1. **Monolithic Single-File Backend (`app.py`)**: Mixing routing, SQL, validation, AI orchestration, and rendering in 130 lines with `panel(n)` dispatching all 30 views by numeric index.
2. **Missing Normalized Tables & Foreign Keys**:
   - `PRAGMA foreign_keys = ON` is never enabled; no indexes or schema version migrations exist.
   - `cases` lacks tracking ID, language, translation, category, brand, batch, dates, seller, location, symptoms, priority, and resolution metadata.
   - `evidence` lacks MIME type, size, extraction status, cached extraction text, perceptual hash, and verification status.
   - Missing tables for `investigation_jobs`, `risk_assessments`, `resolutions`, `case_status_history`, `notifications`, `feedback`, `audit_logs`, `knowledge_documents`/`knowledge_chunks`, and `schema_migrations`.

### 4.3 AI Inference Bottlenecks & Reliability Issues
1. **Blocking Synchronous Investigation (`app.py:50-63`)**: `investigate(cid)` runs evidence extraction + 7 sequential Ollama LLM calls synchronously inside a single POST request. On CPU or 4GB VRAM, this blocks the server and hits browser/proxy timeouts.
2. **Repeated Ollama Health Checks on Every Page Load (`app.py:122`)**: `panel()` calls both `health()` and `model_status()`, making two synchronous HTTP calls to `127.0.0.1:11434` on every navigation (up to 8s+ hang when Ollama is down).
3. **Uncached Subprocess Extraction (`app.py:31-38`)**: Each inspection spawns a new Python process and re-initializes RapidOCR / Faster-Whisper without caching results by SHA-256 file hash.
4. **Unstructured Free-Text Agent Outputs**: Agent outputs are raw unvalidated text concatenated into `cases.report` with no JSON schema validation, retry logic, or structured evidence linkage.
5. **No Multilingual Pipeline**: No language detection, no preservation of separate `original_text` vs `translated_text`, no Telugu/Hindi UI localization.

### 4.4 Incomplete / Stubbed Portal Modules (30 Modules)
- **Consumer Portal (15 modules)**:
  1. *Dashboard*: Only raw status counts; missing charts, recent activity, notifications, quick actions.
  2. *Register Complaint*: Only `product`, `description`, `evidence`; missing multi-step flow, category, batch, dates, seller, location, symptoms, language detection, tracking ID.
  3. *Voice Complaint*: Only static file upload; missing browser mic recording, audio preview, duration, Whisper transcription, language detection, editable preview.
  4. *Evidence Upload*: Basic `<input type="file">`; missing drag-and-drop, previews (image/PDF/audio), SHA-256 display, integrity re-check, file removal.
  5. *Expiry Verification*: Manual `<input type="date">` vs `today` only; no OCR extraction from evidence, no DD/MM/YYYY parsing, no ambiguity confirmation.
  6. *Invoice Analysis*: Raw PDF text dump; no structured invoice field extraction or complaint mismatch comparison.
  7. *Food Image Analysis*: Raw OCR text dump; no separation between OCR label reading and visual condition indicators/manual review workflow.
  8. *Risk Assessment*: Disconnected prompt box calling `llm()`; no deterministic scoring rules, factor breakdown, or missing-evidence warnings.
  9. *Track Complaint*: Flat card list with `<details>`; no stage timeline, status history, or admin remarks.
  10. *AI Food Safety Assistant*: Single-turn form; no chat history, citations, suggested questions, or markdown rendering.
  11. *Complaint History*: Identical to Track Complaint; no search, filters, sorting, pagination, reopen/withdraw.
  12. *Food Safety Awareness*: Raw loop of 1 `knowledge` row; no structured topics or verified FSSAI/WHO citations.
  13. *Resolution Reports*: Global CSV link only; no per-case downloadable PDF resolution report.
  14. *Feedback*: Single textarea overwriting `cases.feedback`; no 1–5 rating, satisfaction choice, duplicate guard, or history.
  15. *Profile Management*: Name & phone only; no password change, language/theme/notification preferences.
- **Administrator Portal (15 modules)**:
  1. *Dashboard*: Basic counts; missing user/risk/escalation KPIs, charts, trends, AI system health.
  2. *User Activation*: Basic loop without search, filters, audit history, or suspension.
  3. *User Management*: Duplicate of activation without search, profile view, suspension/reactivation, or complaint count.
  4. *Complaint Management*: Read-only list; no search, pagination, filters, priority, or assignment.
  5. *AI Investigation*: Blocking POST button + raw `<pre>`; no job progress, agent timeline, structured findings, contradictions, or retry.
  6. *Evidence Verification*: Lists filename + SHA-256 only; no preview, integrity check, extracted text, consistency check, or reviewer remarks.
  7. *Risk Monitoring*: Static notice + full case list; no high-risk prioritization or factor breakdown.
  8. *Duplicate Detection*: Exact SHA-256 count only; no perceptual image hashing, text similarity, or invoice reference matching.
  9. *Knowledge Base*: Single textarea insert; no document upload (TXT/PDF), chunking, search, edit/archive, or version history.
  10. *Resolution Management*: Single dropdown (`Under Review` / `Resolved`); no refund/replacement recommendations, evidence requests, or reviewer reason/audit trail.
  11. *Case Escalation*: Single dropdown (`Escalated`); no reason, priority, deadline, or history.
  12. *Analytics*: Identical to Admin Dashboard; no category, language, monthly trend, risk, or agent performance charts.
  13. *Report Export*: Single unfiltered CSV link; no date/status filters or PDF exports.
  14. *Agent Monitoring*: Raw list of `logs`; no status, timing, duration, errors, retries, or model telemetry.
  15. *System Management*: Static HTML paragraph; no live DB/Ollama/OCR/Whisper/worker/storage diagnostics or config display.

### 4.5 Setup & Deployment Scripts
- `setup.bat` hardcodes `py -3.11` (fails on Python 3.10/3.12 systems).
- `start.bat` launches `app.py` only (no background worker, no duplicate-instance check, no React frontend build serving).
- No `stop.bat` or `.env.example`.

---

## 5. Remediation Plan & Target Architecture

Proceeding to Phase 1–15:
1. Refactor backend into `backend/` (`app.py`, `config.py`, `models/`, `routes/`, `controllers/`, `services/`, `agents/`, `middleware/`, `utils/`, `tests/`) with SQLite versioned migrations preserving all 2 users, 3 cases, 4 evidence files, and 1 knowledge record.
2. Implement secure auth (PBKDF2/scrypt DB-backed admin + users, password change/reset, session expiry, rate limiting, CSRF headers, magic-byte file verification, audit logs).
3. Implement evidence extraction & verification engine (cached by SHA-256 + extractor version, RapidOCR, PyPDF + scanned PDF fallback, Faster-Whisper, perceptual image hashing, structured invoice & expiry parsers, deterministic risk scoring).
4. Implement 11-stage agentic workflow + persistent background job worker + SSE/polling status updates + multilingual (EN/TE/HI) pipeline.
5. Build modern React + Vite + Tailwind + Framer Motion + Lucide + Recharts frontend with dark/light mode, EN/TE/HI UI toggle, landing page, and all 30 interactive portal modules, served cleanly by Flask in production (plus Vite dev mode).
6. Run Pytest + Playwright end-to-end verification across all workflows and produce complete project documentation.
