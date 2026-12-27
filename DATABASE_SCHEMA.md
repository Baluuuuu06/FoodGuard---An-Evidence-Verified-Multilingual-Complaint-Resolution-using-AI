# FoodGuard AI — Database Schema & Migration Guide (`DATABASE_SCHEMA.md`)

**Engine:** SQLite 3 (WAL Journal Mode, `PRAGMA foreign_keys = ON`, `busy_timeout = 10000`)  
**Migration Strategy:** Versioned, non-destructive `schema_migrations` (`v1`, `v2`, `v3`) preserving all legacy `users`, `cases`, `evidence`, `logs`, and `knowledge` rows.

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ cases : owns
    users ||--o{ notifications : receives
    users ||--o{ feedback : submits
    cases ||--o{ evidence : contains
    cases ||--o{ investigation_jobs : queues
    cases ||--o{ logs : records
    cases ||--o{ risk_assessments : scores
    cases ||--o{ resolutions : decides
    cases ||--o{ case_escalations : escalates
    cases ||--o{ case_status_history : tracks
    knowledge ||--o{ knowledge_chunks : splits
    knowledge ||--o{ knowledge_versions : versions
```

---

## 2. Tables & Key Columns

| Table | Purpose | Key Columns & Constraints |
|---|---|---|
| `schema_migrations` | Tracks applied schema versions | `version` PK, `name`, `applied_at` |
| `users` | Consumers and administrators | `id` PK, `email` UNIQUE, `password` (scrypt), `role` (`user`/`admin`), `status` (`Pending`/`Active`/`Rejected`/`Suspended`), `language_pref`, `theme_pref`, `must_change_password` |
| `cases` | Submitted food safety complaints | `id` PK, `tracking_id` UNIQUE (`FG-2026-XXXX`), `owner`, `product`, `brand`, `category`, `batch_number`, `purchase_date`, `mfg_date`, `expiry_date`, `seller_name`, `purchase_location`, `symptoms`, `description` (original preserved), `detected_language`, `translated_description`, `translation_status`, `status`, `priority`, `risk`, `risk_score`, `idempotency_key` |
| `evidence` | Uploaded attachments metadata | `id` PK, `case_id` FK, `name`, `path`, `digest` (SHA-256), `mime_type`, `file_size`, `evidence_type`, `perceptual_hash` (dHash), `extraction_status`, `verification_status`, `extracted_text`, `extracted_metadata_json` |
| `evidence_extraction_cache` | Deduplicates expensive OCR/Whisper runs | `(digest, extractor_version)` PK, `extracted_text`, `metadata_json`, `perceptual_hash` |
| `investigation_jobs` | Persistent background worker queue | `id` PK, `case_id` FK, `status` (`Queued`/`Running`/`Completed`/`Failed`/`Cancelled`), `current_stage`, `progress_pct`, `retry_count`, `cancel_requested` |
| `logs` | Structured agent execution telemetry | `id` PK, `case_id` FK, `job_id`, `agent`, `status`, `duration_ms`, `model_used`, `retry_count`, `error_message`, `structured_output_json` |
| `risk_assessments` | Transparent deterministic risk scoring | `id` PK, `case_id` FK, `risk_level`, `score`, `factors_json`, `missing_info_json`, `requires_urgent_review` |
| `resolutions` | Human reviewer decisions | `id` PK, `case_id` FK, `decision`, `reviewer_id`, `reason`, `refund_recommended`, `replacement_recommended` |
| `case_escalations` | Internal escalation tracking | `id` PK, `case_id` FK, `reason`, `priority`, `responsible_reviewer`, `deadline`, `follow_up_status` |
| `case_status_history` | Chronological status transitions | `id` PK, `case_id` FK, `old_status`, `new_status`, `changed_by`, `remarks` |
| `notifications` | In-app consumer & account alerts | `id` PK, `user_id`, `title`, `message`, `category`, `case_id`, `is_read` |
| `knowledge` / `knowledge_chunks` / `knowledge_versions` | Versioned RAG knowledge base | Chunked documents with source metadata & token arrays |
| `feedback` | Consumer satisfaction ratings | `id` PK, `case_id` FK, `user_id`, `rating` (1–5), `satisfaction`, UNIQUE(`case_id`, `user_id`) |
| `audit_logs` | Immutable admin & security events | `actor_id`, `actor_role`, `action`, `target_type`, `target_id`, `details_json`, `ip_address` |
| `assistant_messages` | Conversational assistant history | `user_id`, `case_id`, `role`, `content`, `citations_json`, `model_used` |
| `login_attempts` | Brute-force rate-limiting records | `identifier`, `ip_address`, `success`, `attempted_at` |

---

## 3. Backup & Restore Instructions

- **Backup:** Stop FoodGuard (`stop.bat`), then copy `foodguard.db` (plus `foodguard.db-wal` / `foodguard.db-shm` if present) and the `uploads/` folder into a timestamped backup directory.
- **Restore:** Stop FoodGuard, replace `foodguard.db` and `uploads/` from the backup directory, and run `.venv\Scripts\python.exe -c "from backend.models.database import run_migrations; run_migrations()"` before starting.
