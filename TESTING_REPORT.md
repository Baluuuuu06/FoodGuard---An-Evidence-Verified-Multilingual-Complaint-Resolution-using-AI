# FoodGuard AI — Testing & Verification Report (`TESTING_REPORT.md`)

**Verification Date:** 2026-12-14  
**Environment:** Windows 64-bit, Python 3.10.0 (`.venv`), Node.js v20.19.4, AMD Ryzen 5 5600H, NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM), 7.34 GiB System RAM, Ollama `v0.5.12` (`qwen2.5:1.5b`, 986 MB).

---

## 1. Automated Backend Suite & Code Coverage

**Command:** `.venv\Scripts\python.exe -m pytest backend/tests --cov=backend --cov-report=term-missing -v`  
**Outcome:** **42 passed, 0 failed in 78.34s** — **84% total statement coverage** (`3555` statements, `583` missed across `backend/`).

| Test Suite File | Verified Scope | Count & Status |
|---|---|---|
| `test_evidence_and_parsers.py` | Expiry formats (`DD/MM/YYYY`, ambiguous, expired-before-purchase), RapidOCR on labels, PyPDF invoices + mismatch detection, dHash similarity, Faster-Whisper `bread_voice.wav`, scanned-PDF OCR fallback, deterministic scoring | 6 PASSED |
| `test_evidence_fixtures_extended.py` | Non-expired label, unrelated photo, damaged/mold synthetic packaging, non-speech WAV tone anti-hallucination guard, exact SHA-256 + modified dHash + complaint text duplicate detection | 1 PASSED |
| `test_expanded_coverage.py` | Unauthorized admin/cross-user evidence isolation (`401`/`403`/`404`), KB CRUD + chunk search, case escalations, notifications, PDF resolution reports & CSV formula-safe export | 3 PASSED |
| `test_live_ollama.py` *(Live AI)* | Real `http://127.0.0.1:11434` health & `qwen2.5:1.5b` inference, live EN/TE/HI/code-switched translations, live structured JSON validation & full 11-stage investigation on Telugu complaint + real evidence | 3 PASSED |
| `test_risk_calibration.py` | Parameterized 20-scenario matrix covering `Insufficient evidence`, `Low`, `Moderate`, `High`, and `Critical` + duplicate zero-weight & medical disclaimer guard | 21 PASSED |
| `test_routes_and_streaming.py` | SSE `/api/assistant/chat/stream`, stop/offline degraded handling, case withdrawal/reopen, admin case reassignment, system diagnostics sanitized config | 2 PASSED |
| `test_security_and_auth.py` | One-time admin bootstrap lock (`403`), non-Gmail registration, immediate suspension (`401`), CSRF (`403`), login rate limit (`429`), spoofed PNG upload block (`400`), CSV formula escaping, legacy DB migration copy check | 3 PASSED |
| `test_workflow_and_ai.py` *(Offline/Mocked)* | Multilingual/code-switch detection, full 15-step workflow in offline fallback with prompt injection defense (`409` feedback dup guard, crash recovery), mocked Ollama malformed-JSON bounded retry + idempotency | 3 PASSED |

> **Mocked vs Live AI Distinction:**
> - **Live Local AI:** `test_live_ollama.py` (3 tests), `scripts/verify_live_ollama.py`, `scripts/benchmark_suite.py`, and `scripts/e2e_browser_verify.py` all executed directly against the running local Ollama `v0.5.12` instance with `qwen2.5:1.5b`.
> - **Offline/Mocked Fallback:** `test_workflow_and_ai.py` and offline branches in `test_routes_and_streaming.py` explicitly test deterministic fallback, malformed-JSON retries, and `pending_ai_unavailable` behavior when Ollama is mocked or stopped.

---

## 2. Live Multilingual Translation Check (`scripts/verify_live_ollama.py`)

Executed against live Ollama (`qwen2.5:1.5b`):

| Test Input | Detected Language | Latency | Output Translation | Verification Status |
|---|---|---|---|---|
| Telugu bread mold complaint (`నేను నిన్న...`) | `te` (`unicode_script`) | `6401.2 ms` *(first call)* | "I bought bread at a shop yesterday. After opening, mold appeared on the bread. Please investigate this issue." | `completed` |
| Hindi milk odor complaint (`मैंने कल...`) | `hi` (`unicode_script`) | `673.2 ms` | "I bought milk yesterday from a shop. After opening the packet, there is an unpleasant smell coming out of it. Please investigate this issue." | `completed` |
| Telugu-English code-switched (`Nenu yesterday...`) | `te` (`romanized_lexical_hint`) | `564.8 ms` | "Yesterday I bought a packet of bread at the supermarket. After opening it, I found mold growing inside. Please resolve this issue." | `completed` |
| Bilingual chat query | — | `563.0 ms` | Actionable 2-point evidence/storage response without medical diagnosis | Live SSE / chat OK |

---

## 3. Hardware & Component Benchmarks (`scripts/benchmark_suite.py`)

Measured on Ryzen 5 5600H / RTX 3050 4 GB VRAM / 7.34 GiB RAM with Ollama loaded (`~2136 MB` VRAM used):

- **Flask App Factory Startup:** `724.0 ms`
- **API `/api/health` Average:** `300.3 ms`
- **RapidOCR (`bread_label.png`, 177 chars):** `6468.2 ms`
- **PyPDF Invoice Extraction (`bread_invoice.pdf`, 228 chars):** `318.1 ms`
- **Faster-Whisper `tiny` CPU (`bread_voice.wav`, 130 chars):** `4123.4 ms`
- **Ollama Cold / Warm Inference:** `264.4 ms` cold check / `318.6 ms` warm average
- **Python Process Peak RSS:** `228.7 MB`

---

## 4. Frontend Production Build

- **Command:** `cd frontend; npm run build` (Vite v7.3.8)
- **Outcome:** **Passed in 16.30s** (`2390` modules transformed; code-split lazy route chunks + main bundle `dist/assets/index-u7os5uu7.js` `320.53 kB` / `102.88 kB` gzip).

---

## 5. Live Browser End-to-End Verification (`scripts/e2e_browser_verify.py`)

Executed via Playwright Microsoft Edge against live Flask + Vite production bundle + live Ollama on port `5056` using an isolated copy of `foodguard.db`:
- **Result:** `PHASE 25 LIVE BROWSER DEMONSTRATION PASSED ALL 12 STAGE CHECKS WITH 0 JS ERRORS.`
- **Verified Stages:**
  1. Landing page render (`phase25_01_landing.png`), Light/Dark theme switch (`phase25_02_landing_dark.png`), and EN/TE/HI UI language switcher.
  2. One-time Admin initialization (`admin_live`), traversal of all 15 Administrator sidebar modules, logout.
  3. Consumer registration (`telugu_demo`), Admin activation (`Active`), Consumer sign-in (`phase25_03_consumer_dashboard.png`).
  4. Telugu complaint registration (`FG-2026-0004`) with `bread_label.png` + `bread_invoice.pdf`.
  5. Evidence preview modal with Zoom In, Rotate Right, and `Verify SHA-256` (`phase25_04_evidence_preview.png`), Expiry Verification, and calibrated `High` Risk Assessment.
  6. Live streaming SSE AI Safety Assistant with FSSAI/WHO KB citations (`phase25_05_streaming_chatbot.png`).
  7. Traversal of all 15 Consumer sidebar modules with 0 console/page JS errors.
  8. Admin live 11-stage AI Investigation on `FG-2026-0004` using `qwen2.5:1.5b` (`phase25_06_live_investigation.png`) + calibrated `High` risk.
  9. Human decision (`Recommend Refund Review`) recorded in `Resolution Management` + verified Consumer notification, complaint tracking stepper, downloadable `.pdf` resolution report, and `5/5 ★` consumer feedback.
  10. Updated Admin Analytics charts (`phase25_07_admin_analytics.png`) and live System Management diagnostics (`phase25_08_system_management.png`).


## Final Autonomous QA & Acceptance Verification (2026-12-18)
- **Backend Regression Suite (`pytest backend/tests -v`):** **52 / 52 passed** in `84.73s` (covers security/CSRF/ownership, evidence OCR/PDF/voice parsing, 20 calibrated risk scenarios, live Ollama `qwen2.5:1.5b`, `FG-2026-0004` cache invalidation & role-reversal detection, multilingual shaped PDFs, reinvestigation, withdrawal, and worker recovery).
- **Frontend Production Build (`cd frontend && npm run build`):** Built cleanly in `10.79s` (`dist/assets/index-B4wLbhq6.js`).
- **36-Step Live Ollama Browser E2E (`http://127.0.0.1:5070`):** Passed in `54s` with `0` console errors and `0` HTTP `>= 400` errors.
- **Multilingual PDF Visual Verification:** Confirmed English, Telugu (`pdf_verify_te.png`), and Hindi (`pdf_verify_hi.png`) PDF reports render with full Indic OpenType shaping and zero black squares.
