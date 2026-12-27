# FoodGuard AI — REST API Documentation (`API_DOCUMENTATION.md`)

All mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) under `/api/*` require a valid session cookie and `X-CSRF-Token` header obtained from `GET /api/auth/session`.

---

## 1. Authentication & Profile (`/api/auth`)

| Method | Endpoint | Access | Description |
|---|---|---|---|
| `GET` | `/api/auth/session` | Public | Returns `{ authenticated, user, csrfToken, adminInitialized }` |
| `POST` | `/api/auth/admin/setup` | Public (1-time) | Initializes first admin when 0 admins exist in DB (`403` afterwards) |
| `POST` | `/api/auth/register` | Public | Registers consumer (`Pending` status); allows any valid email domain |
| `POST` | `/api/auth/login` | Public | Rate-limited login (`portal`: `'user'` or `'admin'`) |
| `POST` | `/api/auth/logout` | Auth | Clears active session |
| `POST` | `/api/auth/change-password` | Auth | Changes current user password |
| `GET/PUT` | `/api/auth/profile` | Auth | Reads or updates name, phone, language, theme, notify prefs, avatar |

---

## 2. Consumer Portal (`/api/consumer`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/consumer/dashboard` | KPIs, status chart breakdown, recent cases, notifications, AI health |
| `GET` | `/api/consumer/cases` | Search, filter (`status`, `risk`, `category`, `language`), sort, paginate |
| `POST` | `/api/consumer/cases` | Create complaint (JSON or `multipart/form-data` with evidence & idempotency key) |
| `GET` | `/api/consumer/cases/<cid>` | Full case detail, evidence, timeline, risk, resolutions, feedback |
| `POST` | `/api/consumer/cases/<cid>/withdraw` | Withdraw active complaint |
| `POST` | `/api/consumer/cases/<cid>/reopen` | Reopen resolved/withdrawn/evidence-pending complaint |
| `POST` | `/api/consumer/voice/transcribe` | Faster-Whisper transcription + language detection + translation |
| `POST` | `/api/consumer/expiry/verify` | Evidence OCR extraction + flexible date evaluation |
| `POST` | `/api/consumer/invoice/analyze` | Structured PDF invoice extraction + complaint mismatch comparison |
| `POST` | `/api/consumer/image/analyze` | Separated OCR label extraction + visual review checklist |
| `POST` | `/api/consumer/risk/assess` | Transparent deterministic risk scoring for case or scenario |
| `GET` | `/api/consumer/awareness` | Verified FSSAI/WHO topics + active KB documents |
| `GET` | `/api/consumer/cases/<cid>/report.pdf` | Download ReportLab PDF resolution report |
| `GET` | `/api/consumer/export.csv` | Formula-safe CSV export of consumer's complaints |
| `GET/POST` | `/api/consumer/feedback` | View feedback history or submit 1–5 rating (once per case) |
| `GET/POST` | `/api/consumer/notifications` & `/read` | List notifications and mark read |

---

## 3. Evidence, Assistant & System

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/evidence/cases/<cid>/upload` | Drag-drop upload with magic-byte check, SHA-256, dHash, auto-extraction |
| `GET` | `/api/evidence/<eid>/content` | Authenticated preview/download with `X-FoodGuard-Integrity` header |
| `GET` | `/api/evidence/<eid>/verify-integrity` | Live SHA-256 byte verification vs DB digest |
| `DELETE` | `/api/evidence/<eid>` | Delete unverified evidence (owner before review or admin) |
| `GET/DELETE` | `/api/assistant/messages` | Fetch or clear conversational assistant history |
| `POST` | `/api/assistant/chat` | RAG-grounded multilingual safety Q&A |
| `GET` | `/api/health` | App, SQLite, Ollama, RapidOCR, Faster-Whisper, Worker status |

---

## 4. Administrator Portal (`/api/admin`, `/api/system`)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/admin/dashboard` | Live platform KPIs, charts, audit trail, worker & AI status |
| `GET` | `/api/admin/users` & `/<uid>/history` | Search/filter users and view user complaint history |
| `POST` | `/api/admin/users/<uid>/status` | Approve (`Active`), `Rejected`, or `Suspended` |
| `POST` | `/api/admin/users/<uid>/reset-password` | Admin-assisted temporary password reset |
| `GET/PATCH` | `/api/admin/cases` & `/<cid>` | Search/filter cases, update status, priority, assignee |
| `POST` | `/api/admin/cases/<cid>/investigate` | Enqueue persistent background investigation job (`202 Accepted`) |
| `GET` | `/api/admin/jobs/<jid>` & `/stream` | Poll or SSE stream job progress & stage |
| `POST` | `/api/admin/jobs/<jid>/cancel` & `/retry` | Cancel or retry background investigation job |
| `GET` | `/api/admin/cases/<cid>/investigation` | Full investigation workspace payload |
| `GET/POST` | `/api/admin/evidence`, `/<eid>/extract`, `/<eid>/verify` | Evidence verification queue, re-extract, human verification |
| `GET` | `/api/admin/risk-monitoring` | Urgent risk queue & factor breakdown |
| `GET` | `/api/admin/duplicates` | Exact SHA-256, dHash image, text similarity, invoice ref detection |
| `GET/POST/PATCH` | `/api/admin/knowledge`, `/upload`, `/search` | Knowledge base CRUD, TXT/PDF ingestion, RAG test |
| `POST` | `/api/admin/cases/<cid>/resolution` | Record human decision, reason, refund/replacement flags |
| `GET/POST/PATCH` | `/api/admin/escalations` | Internal escalation creation and follow-up tracking |
| `GET` | `/api/admin/analytics` | Category, language, monthly, satisfaction, and agent metrics |
| `GET` | `/api/admin/export.csv` & `/cases/<cid>/report.pdf` | Filtered CSV and per-case PDF exports |
| `GET` | `/api/admin/agents/logs` | Agent execution telemetry and job queue |
| `GET` | `/api/system/diagnostics` | Full system, DB migration, storage, and config diagnostics |


## Consumer Transparency, Corrections & Resolution Endpoints (v2.1)
| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/consumer/cases/<id>/investigation-summary?lang=en\|te\|hi` | Sanitized consumer-friendly AI investigation summary, expiry provenance, evidence counts, risk breakdown, and next steps |
| `POST` | `/api/consumer/cases/<id>/resolution-response` | Consumer response (`Accept Resolution`, `Reject Resolution`, `Request Re-investigation`) with feedback and admin notification |
| `POST` | `/api/admin/cases/<id>/translation` | Administrator bilingual translation review & correction (preserves original text and AI working translation) |
| `POST` | `/api/admin/evidence/<id>/correct` | Administrator correction of extracted evidence fields with audit trail (preserves raw extracted text) |
| `GET` | `/api/admin/cases/<id>/investigation?job_id=<id>` | Consolidated Final AI Investigation Summary, job-grouped `investigation_runs` history selector, and 11-stage timeline |
