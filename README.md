# FoodGuard AI

**Evidence-Verified Multilingual Complaint Resolution Using AI**
Version 3.1 · Local-first full-stack academic project

FoodGuard AI helps consumers submit food-related complaints, attach supporting evidence, and track an explainable investigation. Its 11-stage AI-assisted workflow verifies evidence, evaluates risk, proposes routine resolutions, and escalates high-risk or uncertain cases for human review.

[Source repository](https://github.com/Baluuuuu06/FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI) · [Architecture](AUTONOMOUS_ARCHITECTURE.md) · [Demo guide](UPDATED_DEMO_GUIDE.md) · [Testing report](UPDATED_TESTING_REPORT.md)

![FoodGuard AI landing page](docs/screenshots/branding_01_landing.png)

## Problem and solution

Complaint-handling systems can struggle to interpret multilingual reports, validate invoices and packaging labels, recognize contradictory evidence, and consistently escalate urgent cases.

FoodGuard combines structured complaint intake, OCR and audio transcription, deterministic evidence checks, a local language model, and a policy-driven decision gateway. The original complaint and supporting evidence remain available for review.

## Key features

| Feature | What it does |
| --- | --- |
| Multilingual intake | English, Telugu, Hindi, code-switched text and voice submissions |
| Evidence verification | Image/PDF/audio validation, OCR, invoice and label parsing, file hashes and consistency checks |
| Automated investigations | Background worker, 11-stage pipeline, progress timeline and configurable automation policies |
| Risk and escalation | High-risk, contradictory or disputed cases route to a human reviewer |
| Resolution workflow | Requests more evidence, re-investigates, proposes resolutions, records acceptance/rejection and closes eligible cases |
| Consumer portal | Complaint tracking, evidence replacement/withdrawal, summaries and PDF reports |
| Administration | AI operations dashboard, human intervention queue, policy management, analytics and knowledge base |
| Audit trail | Persisted workflow events, investigation records and evidence history |

## Architecture

```mermaid
flowchart TD
  C["Consumer portal"] --> API["Flask REST API"]
  API --> DB[("SQLite + evidence storage")]
  API --> W["Background investigation worker"]
  W --> I["11-stage investigation pipeline"]
  I --> OCR["RapidOCR / PyPDF / Whisper"]
  I --> LLM["Local Ollama Qwen2.5"]
  I --> G["Decision and escalation gateway"]
  G -->|"Missing evidence"| E["Consumer supplies evidence"]
  E --> W
  G -->|"Routine evidence-supported case"| R["Resolution proposed"]
  R -->|"Accepted, eligible for closure"| CL["Internal closure and PDF report"]
  R -->|"Rejected or disputed"| H["Human review"]
  G -->|"High risk or uncertainty"| H
  H --> AD["Administrator portal"]
```

### Investigation stages

| Stage | Agent / check |
| ---: | --- |
| 1 | Intake and required-field validation |
| 2 | Language detection and translation |
| 3 | Evidence extraction using OCR, PDF parsing or speech recognition |
| 4 | Expiry and purchase-date verification |
| 5 | Complaint/evidence consistency |
| 6 | Duplicate detection |
| 7 | Risk assessment |
| 8 | Knowledge-base retrieval |
| 9 | Advisory resolution recommendation |
| 10 | Critic review for missing evidence and uncertainty |
| 11 | Autonomous decision and human escalation gateway |

See [AI agent workflow](AI_AGENT_WORKFLOW.md), [automation policy](AUTOMATION_POLICY.md) and [system architecture](SYSTEM_ARCHITECTURE.md) for the detailed logic.

## Application previews

| Consumer dashboard | Investigation |
| --- | --- |
| ![Consumer complaint dashboard](docs/screenshots/redesign_03_consumer_dashboard.png) | ![AI investigation interface](docs/screenshots/redesign_04_ai_investigation.png) |

| Resolution | Human oversight |
| --- | --- |
| ![Resolved consumer case](docs/screenshots/e2e_final_consumer_resolved.png) | ![Agent and workflow monitoring](docs/screenshots/redesign_05_agent_monitoring.png) |

Screenshots are from the repository's existing demo and verification assets.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 18, Vite 7, Tailwind CSS, Framer Motion, Recharts |
| Backend | Python 3.10+, Flask 3, REST API and background worker |
| Database | SQLite with WAL and non-destructive schema migrations |
| Local AI | Ollama, Qwen2.5 1.5B, Faster-Whisper |
| Evidence | RapidOCR, PyPDF, Pillow |
| Reports and testing | ReportLab, Pytest, Playwright |

## Project structure

```text
FoodGuard AI/
├── backend/
│   ├── agents/           # Investigation orchestration
│   ├── middleware/       # Authentication and input protection
│   ├── models/           # SQLite schema and repositories
│   ├── routes/           # Consumer, admin, evidence and system API
│   ├── services/         # OCR, model, policy, reports and workflow
│   └── tests/            # Regression and integration tests
├── frontend/
│   └── src/              # React interface and portals
├── docs/screenshots/     # Existing application screenshots
├── sample_inputs/        # Synthetic evidence for demonstrations
├── scripts/              # Verification and benchmarking
├── requirements.txt
├── .env.example
├── setup.bat
├── start.bat
└── stop.bat
```

## Quick start (Windows)

Prerequisites: Python 3.11 (recommended), Node.js 22.12+ (or 24), npm, Ollama and a writable project directory. First-time OCR/speech/model setup may need internet access and additional disk space. Local CPU inference can be slow.

```bash
git clone https://github.com/Baluuuuu06/FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI.git
cd FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI
```

1. Install Ollama and make its command available in your terminal.
2. Run `setup.bat` from the repository root. It creates the virtual environment, installs backend and frontend dependencies, builds the UI, runs migrations, and checks the local model configuration.
3. Review the generated `.env` using [the example](.env.example). Use only local/demo data for an initial run.
4. Run `start.bat`, then open [http://127.0.0.1:5000](http://127.0.0.1:5000).
5. Initialize an administrator through the Admin Portal on a fresh database; use your own strong credentials. Register a consumer to test the complaint flow.

Use `stop.bat` to stop the local services. If the model is missing, run `ollama pull qwen2.5:1.5b` and confirm the local Ollama service is running. Check [README.txt](README.txt) for a short setup/troubleshooting checklist.

### Manual setup (PowerShell)

If you prefer explicit commands, create an isolated environment and build the interface:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Set-Location frontend
npm ci
npm run build
Set-Location ..
```

Create a local `.env` by copying `.env.example`. With Ollama running and the model available, start the application:

```powershell
ollama pull qwen2.5:1.5b
.\.venv\Scripts\python.exe -m backend.app
```

## Configuration

| Variable | Purpose |
| --- | --- |
| `FOODGUARD_DB_PATH` | Local SQLite database path |
| `FOODGUARD_UPLOAD_DIR` | Evidence storage path |
| `FOODGUARD_SECRET_KEY` | Set your own persistent, random signing key for deployment |
| `OLLAMA_HOST` | Local Ollama API address (default: `http://127.0.0.1:11434`) |
| `OLLAMA_MODEL` | Model tag (default: `qwen2.5:1.5b`) |
| `WHISPER_MODEL` | Speech recognition model (default: `tiny`) |

See [.env.example](.env.example) for all options, including optional administrator provisioning and worker settings. Do not commit real keys, passwords, private complaint data or uploaded sensitive evidence.

## Demo scenario

1. Register as a consumer and submit a food-related complaint.
2. Use the [synthetic label and invoice fixtures](sample_inputs/README.txt) to provide supporting evidence.
3. Follow the investigation timeline and any request for more evidence.
4. Review the outcome, accept or dispute a recommendation and export a report.
5. Check the administrator's monitoring and escalation views.

## Testing and verification

From the repository root, using an isolated database and the virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
npm --prefix frontend run build
node check_timeline.mjs
.\.venv\Scripts\python.exe scripts/verify_live_ollama.py
```

Historical project verification and the browser walkthrough are documented in [TESTING_REPORT.md](TESTING_REPORT.md), [UPDATED_TESTING_REPORT.md](UPDATED_TESTING_REPORT.md) and [E2E_VERIFICATION_REPORT.md](E2E_VERIFICATION_REPORT.md).

**Latest independent review (31 December 2026):** the untouched application baseline and the separate hardening [PR #1](https://github.com/Baluuuuu06/FoodGuard---An-Evidence-Verified-Multilingual-Complaint-Resolution-using-AI/pull/1) both returned 50 passed, 4 failed and 3 skipped backend tests in the sandbox. The four failures were identical in both runs; live Ollama was unavailable. The review branch's frontend production build succeeded. The code PR remains unmerged pending verification of the outstanding tests.

## Limitations and safeguards

- FoodGuard is a triage and documentation prototype, not a food-safety certification or medical diagnostic tool.
- Without an optional configured vision model, image processing extracts visible text; it does not reliably establish physical spoilage or contamination.
- Local language-model translations and recommendations can be imperfect. The original complaint and uncertain evidence require human review.
- Resolution recommendations are advisory. The platform does not execute real refunds or replace regulatory or medical decisions.
- Protect uploaded evidence, credentials and databases before any public deployment.

## Further documentation

| Documentation | Contents |
| --- | --- |
| [Autonomous architecture](AUTONOMOUS_ARCHITECTURE.md) | Events and lifecycle orchestration |
| [AI agent workflow](AI_AGENT_WORKFLOW.md) | Agent sequence and guardrails |
| [Automation policy](AUTOMATION_POLICY.md) | Decision policies and escalation |
| [API documentation](API_DOCUMENTATION.md) | Consumer and admin API |
| [Database schema](DATABASE_SCHEMA.md) | Tables and migrations |
| [System architecture](SYSTEM_ARCHITECTURE.md) | Components and data flows |
| [Security report](SECURITY_REPORT.md) | Access, evidence and protections |
| [Admin monitoring](ADMIN_MONITORING_GUIDE.md) | AI operations and intervention |
| [Demo guide](UPDATED_DEMO_GUIDE.md) | End-to-end demonstration |
| [Known limitations](KNOWN_LIMITATIONS.md) | Runtime, AI and domain constraints |

## Maintainer

[Bala Subrahmanyam Pasumarty](https://github.com/Baluuuuu06) · [Portfolio](https://my-portfolio-cdxs.vercel.app/)
