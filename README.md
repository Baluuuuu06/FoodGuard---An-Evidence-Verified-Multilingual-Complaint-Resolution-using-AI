# FoodGuard AI — Evidence-Verified Multilingual Complaint Resolution Using AI

**Institutional Project:** St. Ann's College of Engineering & Technology  
**Version:** `3.1` (Autonomous Event-Driven & Premium UI Build)  
**Stack:** React 18 · Vite 7 · Tailwind CSS · Framer Motion · Recharts · Python 3.10+ / Flask 3 · SQLite (WAL) · Ollama (`qwen2.5:1.5b`) · RapidOCR · PyPDF · Faster-Whisper · Playwright / ReportLab

---

## Table of Contents

- [Overview](#overview)
- [Key Capabilities](#key-capabilities)
- [Autonomous 11-Stage Architecture](#autonomous-11-stage-architecture)
- [Portal Modules (30 Total)](#portal-modules-30-total)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick Start (Windows)](#quick-start-windows)
- [Configuration (.env)](#configuration-env)
- [Testing & Verification](#testing--verification)
- [Known Limitations & Safety Disclaimers](#known-limitations--safety-disclaimers)
- [Documentation Index](#documentation-index)

---

## Overview

**FoodGuard AI** is a full-stack, local-first food safety complaint triage and evidence verification platform. Consumers can submit complaints in **English**, **Telugu (`తెలుగు`)**, **Hindi (`हिन्दी`)**, romanized code-switched text, or **voice recordings**, attach packaging photos and purchase invoices, and track an automated **11-stage investigation pipeline** backed by deterministic verification and local LLM synthesis (`qwen2.5:1.5b` via Ollama).

Routine complaints with sufficient verified evidence progress autonomously from submission to resolution proposal and closure upon consumer acceptance, while high-risk symptoms, contradictions, repeated retries, and disputed cases escalate automatically to an **Administrator Human Intervention Queue**.

---

## Key Capabilities

- **Event-Driven Autonomous Orchestration:** Persists idempotent lifecycle events (`workflow_events`) and enforces configurable rules (`automation_policies`), including auto-activation, auto-queued investigation, bounded missing-evidence requests, auto-reinvestigation on new uploads, and human safety-net escalations.
- **Multilingual Intake & UI:** Full **English**, **Telugu**, and **Hindi** interface switching (`i18n`), automatic script & romanized code-switch detection, verbatim original text preservation, glossary-anchored translation, and human bilingual review overrides.
- **Deterministic Evidence Verification:** Magic-byte + Pillow/PyPDF upload validation, SHA-256 integrity hashing & extraction caching, perceptual image hashing (dHash) for duplicate detection, **RapidOCR** label text extraction, **PyPDF** + scanned-PDF OCR fallback for invoices, and **Faster-Whisper** (`tiny`, `int8`) voice transcription.
- **Live Local Ollama AI (`qwen2.5:1.5b`):** 4-state live UI telemetry (`AI Online`, `AI Offline`, `AI Processing`, `AI Degraded Mode`), streaming SSE AI Safety Assistant with FSSAI/WHO knowledge retrieval, and structured JSON output with bounded retries.
- **Security & Role-Based Portals:** Separate 15-module Consumer and Administrator portals with `scrypt` password hashing, one-time secure admin initialization (no hardcoded credentials), login rate limiting (`login_attempts`), CSRF header validation (`X-CSRF-Token`), immediate user suspension, and audit logging.
- **Shaped Multilingual PDF & Safe CSV Exports:** Generates A4 PDF complaint reports (via headless Microsoft Edge/Playwright with Indic OpenType shaping using `Nirmala.ttc`, plus ReportLab fallback) and formula-injection-sanitized CSV exports.
- **Graceful Offline Resilience:** Core complaint registration, evidence upload, expiry/invoice/risk verification, human review workflows, and PDF/CSV exports continue operating even when Ollama is offline.

---

## Autonomous 11-Stage Architecture

```mermaid
flowchart TD
  R["ConsumerRegistered"] -->|"auto_activate_consumers = true"| A["Active Consumer Account"]
  S["ComplaintSubmitted"] -->|"auto_queue_investigation = true"| Q["InvestigationQueued (Worker)"]
  Q --> P["Stages 1-10: Intake, Language, OCR/PyPDF/Whisper, Expiry, Consistency, Duplicates, Risk, KB, Draft, Critic"]
  P --> G["Stage 11: Autonomous Decision & Human Escalation Gateway"]
  G -->|"High Risk / Symptoms / Contradictions / Cap Exceeded"| H["Human Review / Escalated -> Admin Intervention Queue"]
  G -->|"Missing Readable Label or Invoice"| E["Needs More Evidence -> Consumer Notified (EN/TE/HI)"]
  E -->|"Consumer Uploads New Non-Duplicate File"| U["EvidenceUploaded -> Auto-Reinvestigation (Capped)"]
  U --> P
  G -->|"Verified Routine Evidence"| PR["ResolutionProposed -> Consumer Accept / Reject / Re-investigate"]
  PR -->|"ResolutionAccepted & auto_close_on_accept = true"| CL["Resolved (Internal Complaint Review Closed) + PDF Report"]
  PR -->|"ResolutionRejected"| H
  PR -->|"ReinvestigationRequested"| Q
```

### 11 Investigation Agents (`backend/agents/orchestrator.py`)

| Stage | Agent | Mode | Responsibility |
|---:|---|---|---|
| 1 | Intake Agent | Deterministic | Validates required fields and flags missing metadata |
| 2 | Language Agent | Script/Lexical + Qwen2.5 | Detects `en`/`te`/`hi`/code-switched text and translates while preserving original text |
| 3 | Evidence Extraction | PyPDF + RapidOCR + Whisper | Extracts text/audio with `(SHA-256, extractor_version)` caching |
| 4 | Expiry Verification | Deterministic | Parses date formats and checks purchase vs. expiry dates |
| 5 | Consistency Agent | Deterministic | Cross-checks complaint claims against extracted label/invoice fields |
| 6 | Duplicate Detection | Deterministic | Computes SHA-256 exact match, image dHash distance, and text similarity |
| 7 | Risk Assessment | Deterministic | Calibrated `0–100` risk score and urgency flagging |
| 8 | Knowledge Retrieval | Deterministic RAG | Retrieves matching FSSAI / WHO and Knowledge Base guidance chunks |
| 9 | Resolution Recommendation | Qwen2.5 JSON + Fallback | Synthesizes advisory resolution with prompt-injection boundaries |
| 10 | Critic Agent | Deterministic Audit | Flags missing evidence, contradictions, and uncertain translations |
| 11 | Decision & Escalation Gateway | Policy Engine | Routes to `Needs More Evidence`, `Resolution Proposed`, or `Human Review` |

---

## Portal Modules (30 Total)

| Consumer Portal (15 Modules) | Administrator Portal (15 Modules) |
|---|---|
| 1. Dashboard | 1. Dashboard (AI Operations Centre) |
| 2. Register Complaint | 2. User Activation |
| 3. Voice Complaint | 3. User Management |
| 4. Evidence Upload | 4. Complaint Management |
| 5. Expiry Verification | 5. AI Investigation |
| 6. Invoice Analysis | 6. Evidence Verification |
| 7. Food Image Analysis | 7. Risk Monitoring |
| 8. Risk Assessment | 8. Duplicate Detection |
| 9. Track Complaint | 9. Knowledge Base |
| 10. AI Safety Assistant | 10. Resolution Management |
| 11. Complaint History | 11. Case Escalation |
| 12. Food Safety Awareness | 12. Analytics |
| 13. Resolution Reports | 13. Report Export |
| 14. Feedback | 14. Agent Monitoring |
| 15. Profile Management | 15. System Management (Automation Policies & Diagnostics) |

---

## Tech Stack

- **Frontend:** React 18, Vite 7, Tailwind CSS 3, Framer Motion, Lucide React, Recharts, `@fontsource-variable/inter`
- **Backend:** Python 3.10+, Flask 3, Flask-CORS, Python-dotenv
- **Database:** SQLite (`WAL` mode, non-destructive migrations `v1`–`v6`)
- **AI / OCR / Speech:** Ollama (`qwen2.5:1.5b`), RapidOCR (`rapidocr-onnxruntime==1.4.4`), PyPDF, Pillow, Faster-Whisper (`tiny`, `int8`, `cpu`)
- **PDF & Testing:** Playwright (headless Microsoft Edge + `Nirmala.ttc` Indic shaping), ReportLab fallback, Pytest, `pytest-cov`

---

## Project Structure

```text
FoodGuard31/
├── backend/
│   ├── app.py                  # Flask application factory & SPA serving
│   ├── config.py               # Environment-driven configuration
│   ├── agents/orchestrator.py  # 11-stage investigation orchestrator
│   ├── middleware/             # Auth, rate limiting, CSRF, upload & CSV guards
│   ├── models/                 # SQLite connection manager, migrations v1-v6, repositories
│   ├── routes/                 # auth, consumer, admin, evidence, assistant, system APIs
│   ├── services/               # LLM, OCR/Whisper extraction, parser, risk, decision, PDF
│   └── tests/                  # 57 automated unit, security, calibration & live Ollama tests
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   └── src/                    # React 18 portals, i18n translations, theme & auth contexts
├── sample_inputs/              # Synthetic labels, invoices, and voice test samples
├── scripts/                    # E2E browser verification, benchmarks, live Ollama checks
├── docs/screenshots/           # Verification screenshots
├── check_setup.py              # Environment, DB, OCR, Whisper, build & Ollama check
├── check_timeline.mjs          # Consumer timeline state assertions
├── setup.bat                   # First-time Windows environment setup
├── start.bat                   # Start Ollama (if available), backend, worker & browser
├── stop.bat                    # Clean shutdown of FoodGuard processes
├── diagnose.bat                # Full environment diagnostics
├── diagnose_model.bat          # Ollama model & API diagnostics
├── requirements.txt
└── .env.example
```

---

## Prerequisites

- **Windows 10/11 (64-bit)**
- **Python 3.10+** (64-bit, with `venv` and `pip`)
- **Node.js 20.19+ / 22+ LTS** and `npm`
- **Ollama for Windows** (`ollama pull qwen2.5:1.5b`)
- **Microsoft Edge** (pre-installed on Windows 11) and **Nirmala UI** (`C:\Windows\Fonts\Nirmala.ttc`) for Indic PDF shaping

---

## Quick Start (Windows)

1. **Clone the repository and enter the project folder:**
   ```powershell
   git clone https://github.com/Baluuuuu06/FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI.git
   cd FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI
   ```

2. **Install Ollama and pull the local model:**
   ```powershell
   ollama pull qwen2.5:1.5b
   ```

3. **Run first-time setup** (creates `.venv`, installs `requirements.txt`, installs & builds `frontend/`, creates `.env` from `.env.example`, runs safe migrations, and checks setup):
   ```cmd
   setup.bat
   ```

4. **Start the application** (starts Ollama if stopped, launches Flask + background investigation worker on `http://127.0.0.1:5000`, and opens the browser):
   ```cmd
   start.bat
   ```

5. **First-time Administrator Setup:**
   Open `http://127.0.0.1:5000`, select **Admin Portal → Initialize Administrator Account** (or configure `FOODGUARD_ADMIN_ID` and `FOODGUARD_ADMIN_PASSWORD` in `.env` before starting).

6. **Diagnostics & Shutdown:**
   ```cmd
   diagnose.bat
   stop.bat
   ```

---

## Configuration (.env)

`setup.bat` copies `.env.example` to `.env` automatically if `.env` does not exist.

| Variable | Default | Description |
|---|---|---|
| `FOODGUARD_HOST` / `FOODGUARD_PORT` | `127.0.0.1` / `5000` | Flask bind address and port |
| `FOODGUARD_SECRET_KEY` | *(auto-generated `secret.key`)* | Session & CSRF signing secret (set a 64-char hex key for production) |
| `FOODGUARD_DB_PATH` | `foodguard.db` | SQLite database file path |
| `FOODGUARD_UPLOAD_DIR` | `uploads` | Uploaded evidence directory |
| `OLLAMA_HOST` / `OLLAMA_MODEL` | `http://127.0.0.1:11434` / `qwen2.5:1.5b` | Local Ollama endpoint and model tag |
| `OLLAMA_NUM_CTX` / `OLLAMA_NUM_PREDICT` | `4096` / `512` | Context window and generation token limit |
| `OLLAMA_USE_GPU` | `auto` | Set `false` to force CPU-only inference |
| `WHISPER_MODEL` / `WHISPER_DEVICE` | `tiny` / `cpu` | Faster-Whisper speech-to-text config (`int8`) |
| `FOODGUARD_WORKER_POLL_SECONDS` | `1.5` | Background worker polling interval |

> Keep `.env`, `secret.key`, `foodguard.db*`, `uploads/`, and `backups/` private; all are excluded by `.gitignore`.

---

## Testing & Verification

```powershell
# 1. Backend regression & live Ollama suite (57 tests) with coverage
.\.venv\Scripts\python.exe -m pytest backend/tests --cov=backend --cov-report=term-missing -v

# 2. Frontend production bundle
npm --prefix frontend run build

# 3. Consumer timeline state assertions
node check_timeline.mjs

# 4. Live Ollama multilingual & chat check
.\.venv\Scripts\python.exe scripts/verify_live_ollama.py

# 5. Isolated Playwright Edge end-to-end verification (uses isolated temp DB)
.\.venv\Scripts\python.exe review_browser.py verify_main
.\.venv\Scripts\python.exe review_landing.py
```

---

## Known Limitations & Safety Disclaimers

- **No Automated Visual Spoilage Detection:** `OLLAMA_VISION_MODEL` defaults to empty (`""`) for 4–6 GB VRAM hardware compatibility; image analysis performs RapidOCR text extraction only, while visual defects require human inspection.
- **1.5B Local Translation Precision:** `qwen2.5:1.5b` may occasionally produce imperfect Telugu/Hindi translations; original text is always preserved verbatim, glossary/role-reversal checks flag uncertainty, and administrators can record human-reviewed translations.
- **Advisory Recommendations Only:** FoodGuard AI supports documentation and triage; refund/replacement recommendations do not execute live payments or replace medical/regulatory action.

---

## Documentation Index

- [AUTONOMOUS_ARCHITECTURE.md](AUTONOMOUS_ARCHITECTURE.md) — Event-driven v3.0+ architecture & flowcharts
- [AI_AGENT_WORKFLOW.md](AI_AGENT_WORKFLOW.md) — 11-stage agentic pipeline & guardrails
- [AUTOMATION_POLICY.md](AUTOMATION_POLICY.md) — Policy keys, thresholds & escalation rules
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — REST & SSE endpoints reference
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) — Schema & non-destructive migrations
- [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md) — System components & data flow
- [SECURITY_REPORT.md](SECURITY_REPORT.md) — Authentication, CSRF, upload & CSV protections
- [TESTING_REPORT.md](TESTING_REPORT.md) / [UPDATED_TESTING_REPORT.md](UPDATED_TESTING_REPORT.md) — Test coverage & E2E verification reports
- [DEMO_GUIDE.md](DEMO_GUIDE.md) / [UPDATED_DEMO_GUIDE.md](UPDATED_DEMO_GUIDE.md) — Walkthrough scripts
- [PREMIUM_REVIEW.md](PREMIUM_REVIEW.md) — v3.1 UI, timeline & browser review notes
- [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md) — Hardware, model & domain boundaries
