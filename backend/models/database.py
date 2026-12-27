"""SQLite connection manager, transaction helpers, and non-destructive schema migrations."""
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional
from werkzeug.security import generate_password_hash

from backend.config import Config

_SCHEMA_LOCK = threading.Lock()


def utc_now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = Path(db_path or Config.DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


@contextmanager
def transaction(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    return column in cols


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    if not _column_exists(conn, table, column):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def run_migrations(db_path: Optional[Path] = None) -> None:
    """Apply idempotent schema migrations while preserving all existing records."""
    with _SCHEMA_LOCK:
        conn = get_connection(db_path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    name TEXT,
                    email TEXT UNIQUE,
                    phone TEXT,
                    password TEXT,
                    status TEXT DEFAULT 'Pending'
                );

                CREATE TABLE IF NOT EXISTS cases (
                    id INTEGER PRIMARY KEY,
                    owner TEXT,
                    description TEXT,
                    product TEXT,
                    status TEXT DEFAULT 'Submitted',
                    risk TEXT DEFAULT 'Unassessed',
                    report TEXT DEFAULT '',
                    feedback TEXT DEFAULT '',
                    created TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS evidence (
                    id INTEGER PRIMARY KEY,
                    case_id INTEGER,
                    name TEXT,
                    path TEXT,
                    digest TEXT
                );

                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY,
                    case_id INTEGER,
                    agent TEXT,
                    result TEXT,
                    created TEXT DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY,
                    body TEXT
                );
                """
            )
            applied = {
                r["version"] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }

            if 1 not in applied:
                # V1: Extend core tables safely without dropping or overwriting data
                user_cols = [
                    ("role", "TEXT NOT NULL DEFAULT 'user'"),
                    ("created_at", "TEXT DEFAULT ''"),
                    ("updated_at", "TEXT DEFAULT ''"),
                    ("language_pref", "TEXT DEFAULT 'en'"),
                    ("theme_pref", "TEXT DEFAULT 'light'"),
                    ("notify_prefs", "TEXT DEFAULT '{\"in_app\":true,\"status_updates\":true,\"evidence_updates\":true}'"),
                    ("avatar_url", "TEXT DEFAULT ''"),
                    ("must_change_password", "INTEGER DEFAULT 0"),
                    ("last_login_at", "TEXT DEFAULT ''"),
                    ("status_reason", "TEXT DEFAULT ''"),
                ]
                for col, cdef in user_cols:
                    _add_column_if_missing(conn, "users", col, cdef)

                case_cols = [
                    ("tracking_id", "TEXT"),
                    ("brand", "TEXT DEFAULT ''"),
                    ("category", "TEXT DEFAULT 'Other'"),
                    ("batch_number", "TEXT DEFAULT ''"),
                    ("purchase_date", "TEXT DEFAULT ''"),
                    ("mfg_date", "TEXT DEFAULT ''"),
                    ("expiry_date", "TEXT DEFAULT ''"),
                    ("seller_name", "TEXT DEFAULT ''"),
                    ("purchase_location", "TEXT DEFAULT ''"),
                    ("symptoms", "TEXT DEFAULT ''"),
                    ("language", "TEXT DEFAULT 'auto'"),
                    ("detected_language", "TEXT DEFAULT 'en'"),
                    ("translated_description", "TEXT DEFAULT ''"),
                    ("translation_status", "TEXT DEFAULT 'not_needed'"),
                    ("priority", "TEXT DEFAULT 'Normal'"),
                    ("assigned_to", "TEXT DEFAULT ''"),
                    ("risk_score", "INTEGER DEFAULT 0"),
                    ("resolution_decision", "TEXT DEFAULT ''"),
                    ("reviewer_id", "TEXT DEFAULT ''"),
                    ("reviewer_notes", "TEXT DEFAULT ''"),
                    ("idempotency_key", "TEXT"),
                    ("updated_at", "TEXT DEFAULT ''"),
                ]
                for col, cdef in case_cols:
                    _add_column_if_missing(conn, "cases", col, cdef)

                ev_cols = [
                    ("mime_type", "TEXT DEFAULT 'application/octet-stream'"),
                    ("file_size", "INTEGER DEFAULT 0"),
                    ("evidence_type", "TEXT DEFAULT 'other'"),
                    ("perceptual_hash", "TEXT DEFAULT ''"),
                    ("extraction_status", "TEXT DEFAULT 'Uploaded'"),
                    ("verification_status", "TEXT DEFAULT 'Pending Review'"),
                    ("extracted_text", "TEXT DEFAULT ''"),
                    ("extracted_metadata_json", "TEXT DEFAULT '{}'"),
                    ("extractor_version", "TEXT DEFAULT ''"),
                    ("verified_by", "TEXT DEFAULT ''"),
                    ("verification_notes", "TEXT DEFAULT ''"),
                    ("uploaded_at", "TEXT DEFAULT ''"),
                    ("updated_at", "TEXT DEFAULT ''"),
                ]
                for col, cdef in ev_cols:
                    _add_column_if_missing(conn, "evidence", col, cdef)

                log_cols = [
                    ("job_id", "INTEGER"),
                    ("status", "TEXT DEFAULT 'Completed'"),
                    ("started_at", "TEXT DEFAULT ''"),
                    ("completed_at", "TEXT DEFAULT ''"),
                    ("duration_ms", "INTEGER DEFAULT 0"),
                    ("model_used", "TEXT DEFAULT ''"),
                    ("error_message", "TEXT DEFAULT ''"),
                    ("retry_count", "INTEGER DEFAULT 0"),
                    ("structured_output_json", "TEXT DEFAULT '{}'"),
                ]
                for col, cdef in log_cols:
                    _add_column_if_missing(conn, "logs", col, cdef)

                kb_cols = [
                    ("title", "TEXT DEFAULT 'Food Safety Prototype Guidance'"),
                    ("source", "TEXT DEFAULT 'FoodGuard Prototype'"),
                    ("category", "TEXT DEFAULT 'General'"),
                    ("version", "INTEGER DEFAULT 1"),
                    ("status", "TEXT DEFAULT 'Active'"),
                    ("created_by", "TEXT DEFAULT 'system'"),
                    ("created_at", "TEXT DEFAULT ''"),
                    ("updated_at", "TEXT DEFAULT ''"),
                ]
                for col, cdef in kb_cols:
                    _add_column_if_missing(conn, "knowledge", col, cdef)

                # Backfill tracking IDs for legacy cases
                existing_cases = conn.execute("SELECT id, tracking_id, created, feedback, owner FROM cases").fetchall()
                for row in existing_cases:
                    if not row["tracking_id"]:
                        tid = f"FG-2026-{int(row['id']):04d}"
                        conn.execute("UPDATE cases SET tracking_id = ? WHERE id = ?", (tid, row["id"]))

                # Backfill evidence file metadata if files exist on disk
                existing_ev = conn.execute("SELECT id, name, path, file_size FROM evidence").fetchall()
                for erow in existing_ev:
                    fpath = Config.UPLOAD_DIR / erow["path"]
                    ext = Path(erow["path"]).suffix.lower()
                    etype = "image" if ext in {".jpg", ".jpeg", ".png", ".webp"} else (
                        "pdf" if ext == ".pdf" else ("audio" if ext in {".wav", ".mp3", ".m4a", ".ogg", ".webm"} else "other")
                    )
                    fsize = fpath.stat().st_size if fpath.is_file() else (erow["file_size"] or 0)
                    conn.execute(
                        "UPDATE evidence SET evidence_type = ?, file_size = ? WHERE id = ?",
                        (etype, fsize, erow["id"]),
                    )

                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (1, 'extend_legacy_tables')"
                )

            if 2 not in applied:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS evidence_extraction_cache (
                        digest TEXT NOT NULL,
                        extractor_version TEXT NOT NULL,
                        mime_type TEXT DEFAULT '',
                        extracted_text TEXT DEFAULT '',
                        metadata_json TEXT DEFAULT '{}',
                        perceptual_hash TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        PRIMARY KEY (digest, extractor_version)
                    );

                    CREATE TABLE IF NOT EXISTS investigation_jobs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        triggered_by TEXT DEFAULT '',
                        status TEXT NOT NULL DEFAULT 'Queued',
                        current_stage TEXT DEFAULT 'Queued',
                        progress_pct INTEGER DEFAULT 0,
                        retry_count INTEGER DEFAULT 0,
                        max_retries INTEGER DEFAULT 2,
                        cancel_requested INTEGER DEFAULT 0,
                        error_message TEXT DEFAULT '',
                        started_at TEXT DEFAULT '',
                        completed_at TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS risk_assessments (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        risk_level TEXT NOT NULL,
                        score INTEGER NOT NULL DEFAULT 0,
                        factors_json TEXT NOT NULL DEFAULT '[]',
                        missing_info_json TEXT NOT NULL DEFAULT '[]',
                        requires_urgent_review INTEGER DEFAULT 0,
                        ai_explanation TEXT DEFAULT '',
                        assessed_by TEXT DEFAULT 'system',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS resolutions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        decision TEXT NOT NULL,
                        reviewer_id TEXT NOT NULL,
                        reason TEXT NOT NULL DEFAULT '',
                        refund_recommended INTEGER DEFAULT 0,
                        replacement_recommended INTEGER DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS case_escalations (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        reason TEXT NOT NULL,
                        priority TEXT NOT NULL DEFAULT 'High',
                        responsible_reviewer TEXT NOT NULL DEFAULT '',
                        deadline TEXT DEFAULT '',
                        follow_up_status TEXT NOT NULL DEFAULT 'Open',
                        escalated_by TEXT NOT NULL,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS case_status_history (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        old_status TEXT DEFAULT '',
                        new_status TEXT NOT NULL,
                        changed_by TEXT NOT NULL,
                        remarks TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS notifications (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        message TEXT NOT NULL,
                        category TEXT DEFAULT 'info',
                        case_id INTEGER,
                        is_read INTEGER NOT NULL DEFAULT 0,
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS knowledge_chunks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        doc_id INTEGER NOT NULL,
                        chunk_index INTEGER NOT NULL,
                        content TEXT NOT NULL,
                        tokens_json TEXT DEFAULT '[]',
                        FOREIGN KEY (doc_id) REFERENCES knowledge(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS knowledge_versions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        doc_id INTEGER NOT NULL,
                        version INTEGER NOT NULL,
                        title TEXT DEFAULT '',
                        body TEXT NOT NULL,
                        source TEXT DEFAULT '',
                        edited_by TEXT DEFAULT 'system',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (doc_id) REFERENCES knowledge(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS feedback (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        case_id INTEGER NOT NULL,
                        user_id TEXT NOT NULL,
                        rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
                        satisfaction TEXT DEFAULT 'Neutral',
                        comments TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE (case_id, user_id),
                        FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
                    );

                    CREATE TABLE IF NOT EXISTS audit_logs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        actor_id TEXT NOT NULL,
                        actor_role TEXT NOT NULL,
                        action TEXT NOT NULL,
                        target_type TEXT DEFAULT '',
                        target_id TEXT DEFAULT '',
                        details_json TEXT DEFAULT '{}',
                        ip_address TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS assistant_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id TEXT NOT NULL,
                        case_id INTEGER,
                        role TEXT NOT NULL,
                        content TEXT NOT NULL,
                        citations_json TEXT DEFAULT '[]',
                        model_used TEXT DEFAULT '',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE TABLE IF NOT EXISTS login_attempts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        identifier TEXT NOT NULL,
                        ip_address TEXT NOT NULL,
                        success INTEGER NOT NULL DEFAULT 0,
                        attempted_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE INDEX IF NOT EXISTS idx_cases_owner ON cases(owner);
                    CREATE INDEX IF NOT EXISTS idx_cases_status ON cases(status);
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_cases_tracking ON cases(tracking_id);
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_cases_idempotency ON cases(owner, idempotency_key) WHERE idempotency_key IS NOT NULL;
                    CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence(case_id);
                    CREATE INDEX IF NOT EXISTS idx_evidence_digest ON evidence(digest);
                    CREATE INDEX IF NOT EXISTS idx_jobs_status ON investigation_jobs(status);
                    CREATE INDEX IF NOT EXISTS idx_jobs_case ON investigation_jobs(case_id);
                    CREATE INDEX IF NOT EXISTS idx_logs_case ON logs(case_id);
                    CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, is_read);
                    CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_logs(created_at);
                    CREATE INDEX IF NOT EXISTS idx_login_attempts_lookup ON login_attempts(identifier, ip_address, attempted_at);
                    """
                )

                # Seed initial status history for existing cases that have none
                for crow in conn.execute("SELECT id, owner, status, created FROM cases").fetchall():
                    has_hist = conn.execute(
                        "SELECT 1 FROM case_status_history WHERE case_id = ?", (crow["id"],)
                    ).fetchone()
                    if not has_hist:
                        conn.execute(
                            "INSERT INTO case_status_history (case_id, old_status, new_status, changed_by, remarks, created_at) "
                            "VALUES (?, '', ?, ?, 'Initial migrated status', ?)",
                            (crow["id"], crow["status"] or "Submitted", crow["owner"] or "system", crow["created"]),
                        )

                # Seed initial verified food safety knowledge references if only 1 prototype entry exists
                existing_kb = conn.execute("SELECT id, body FROM knowledge").fetchall()
                if not existing_kb:
                    conn.execute(
                        "INSERT INTO knowledge (title, body, source, category, version, status, created_by) VALUES (?, ?, ?, ?, 1, 'Active', 'system')",
                        (
                            "FoodGuard Prototype Safety Disclaimer",
                            "Prototype guidance: preserve packaging and receipt; do not consume suspected unsafe food; refer suspected chemical or microbial contamination to qualified investigation. Refund decisions require human approval. This is not an official regulation.",
                            "FoodGuard Institutional Prototype",
                            "General",
                        ),
                    )
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (2, 'create_normalized_tables_and_indexes')"
                )

            if 3 not in applied:
                # V3: Seed verified FSSAI / WHO consumer safety awareness documents & build chunks
                kb_seeds = [
                    (
                        "FSSAI Consumer Guidance: Date Marking (Best Before vs Expiry)",
                        "According to FSSAI Food Safety and Standards (Labelling and Display) Regulations, 'Use By' or 'Expiry Date' marks the end of the estimated period after which a food product must not be sold or consumed because it may become unsafe. 'Best Before' indicates quality retention; however, consumers should inspect packaging integrity and storage conditions and never assume un-expired food is automatically safe if spoiled or damaged.",
                        "FSSAI (Food Safety and Standards Authority of India) — fssai.gov.in",
                        "Expiry & Labeling",
                    ),
                    (
                        "WHO Five Keys to Safer Food",
                        "World Health Organization (WHO) Five Keys to Safer Food: (1) Keep clean, (2) Separate raw and cooked foods, (3) Cook thoroughly, (4) Keep food at safe temperatures, and (5) Use safe water and raw materials. If food exhibits unusual odor, discoloration, swelling, or leakage, avoid tasting or consuming it.",
                        "WHO (World Health Organization) — who.int/activities/promoting-safe-food-handling",
                        "Food Hygiene & Storage",
                    ),
                    (
                        "Evidence Preservation & Consumer Complaint Procedure",
                        "When reporting a suspected food safety issue: keep the original sealed or remaining product packaging showing batch number, manufacturing date, and expiry date; preserve the purchase invoice or digital receipt; photograph visible defects clearly without altering the sample; and seek medical care promptly if acute illness symptoms occur. FoodGuard AI assists with documentation and triage, while authorized human reviewers handle formal decisions.",
                        "FoodGuard Verified Consumer Workflow & FSSAI Food Safety Connect Guidance",
                        "Complaint Procedures",
                    ),
                ]
                for title, body, source, cat in kb_seeds:
                    exists = conn.execute("SELECT id FROM knowledge WHERE title = ?", (title,)).fetchone()
                    if not exists:
                        conn.execute(
                            "INSERT INTO knowledge (title, body, source, category, version, status, created_by) VALUES (?, ?, ?, ?, 1, 'Active', 'system')",
                            (title, body, source, cat),
                        )

                # Populate knowledge_versions and chunks for all docs lacking them
                docs = conn.execute("SELECT * FROM knowledge").fetchall()
                for d in docs:
                    has_v = conn.execute("SELECT 1 FROM knowledge_versions WHERE doc_id = ?", (d["id"],)).fetchone()
                    if not has_v:
                        conn.execute(
                            "INSERT INTO knowledge_versions (doc_id, version, title, body, source, edited_by) VALUES (?, ?, ?, ?, ?, ?)",
                            (d["id"], d["version"] or 1, d["title"], d["body"], d["source"], d["created_by"] or "system"),
                        )
                    has_c = conn.execute("SELECT 1 FROM knowledge_chunks WHERE doc_id = ?", (d["id"],)).fetchone()
                    if not has_c and d["body"]:
                        import json, re
                        tokens = sorted(set(re.findall(r"[a-z0-9\u0c00-\u0c7f\u0900-\u097f]{2,}", d["body"].lower())))
                        conn.execute(
                            "INSERT INTO knowledge_chunks (doc_id, chunk_index, content, tokens_json) VALUES (?, 0, ?, ?)",
                            (d["id"], d["body"], json.dumps(tokens, ensure_ascii=False)),
                        )

                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (3, 'seed_verified_knowledge_and_chunks')"
                )

            if 4 not in applied:
                # V4: Additional verified FSSAI & WHO food safety knowledge documents (no fabricated phone numbers/statutes)
                extra_kb = [
                    (
                        "WHO Safe Food Storage & Temperature Guidance",
                        "WHO Five Keys guidance emphasizes keeping cooked or perishable food at safe temperatures: do not leave cooked food at room temperature for more than 2 hours, refrigerate perishable items promptly below 5 degrees Celsius, and keep hot food above 60 degrees Celsius prior to serving. Do not thaw frozen food at room temperature.",
                        "World Health Organization (WHO) — who.int/activities/promoting-safe-food-handling",
                        "Food Storage",
                    ),
                    (
                        "FSSAI Packaging & Label Verification Checklist for Consumers",
                        "When evaluating packaged food under FSSAI labelling norms, consumers should verify: product name, net quantity, manufacturer/packer name and address, batch/lot number, manufacturing/packing date, and Expiry or Best Before date. Damaged seals, bulging packs, or missing batch/date stamps should be photographed before reporting.",
                        "FSSAI Labelling & Display Guidance — fssai.gov.in",
                        "Labeling & Packaging",
                    ),
                ]
                import json, re
                for title, body, source, cat in extra_kb:
                    exists = conn.execute("SELECT id FROM knowledge WHERE title = ?", (title,)).fetchone()
                    if not exists:
                        cur = conn.execute(
                            "INSERT INTO knowledge (title, body, source, category, version, status, created_by) VALUES (?, ?, ?, ?, 1, 'Active', 'system')",
                            (title, body, source, cat),
                        )
                        did = int(cur.lastrowid)
                        conn.execute(
                            "INSERT INTO knowledge_versions (doc_id, version, title, body, source, edited_by) VALUES (?, 1, ?, ?, ?, 'system')",
                            (did, title, body, source),
                        )
                        tokens = sorted(set(re.findall(r"[a-z0-9\u0c00-\u0c7f\u0900-\u097f]{2,}", body.lower())))
                        conn.execute(
                            "INSERT INTO knowledge_chunks (doc_id, chunk_index, content, tokens_json) VALUES (?, 0, ?, ?)",
                            (did, body, json.dumps(tokens, ensure_ascii=False)),
                        )
                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (4, 'seed_additional_fssai_who_guidance')"
                )

            if 5 not in applied:
                # V5: Human-reviewed translation, evidence field corrections, duplicate flags, and consumer resolution responses
                for col, cdef in [
                    ("human_translated_description", "TEXT DEFAULT ''"),
                    ("translation_reviewed_by", "TEXT DEFAULT ''"),
                    ("translation_reviewed_at", "TEXT DEFAULT ''"),
                    ("translation_review_notes", "TEXT DEFAULT ''"),
                    ("consumer_resolution_status", "TEXT DEFAULT ''"),
                    ("consumer_resolution_notes", "TEXT DEFAULT ''"),
                    ("consumer_resolution_at", "TEXT DEFAULT ''"),
                ]:
                    _add_column_if_missing(conn, "cases", col, cdef)

                for col, cdef in [
                    ("human_corrected_fields_json", "TEXT DEFAULT ''"),
                    ("corrected_by", "TEXT DEFAULT ''"),
                    ("corrected_at", "TEXT DEFAULT ''"),
                    ("is_duplicate_within_case", "INTEGER DEFAULT 0"),
                    ("duplicate_of_evidence_id", "INTEGER"),
                    ("is_demo_fixture", "INTEGER DEFAULT 0"),
                ]:
                    _add_column_if_missing(conn, "evidence", col, cdef)

                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (5, 'accuracy_corrections_and_consumer_response')"
                )

            if 6 not in applied:
                # V6: Autonomous orchestration events, policy thresholds, and autonomous case tracking
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS workflow_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_type TEXT NOT NULL,
                        case_id INTEGER,
                        user_id TEXT DEFAULT '',
                        actor TEXT NOT NULL DEFAULT 'system',
                        idempotency_key TEXT,
                        status TEXT NOT NULL DEFAULT 'Processed',
                        decision_code TEXT DEFAULT '',
                        reason TEXT DEFAULT '',
                        payload_json TEXT DEFAULT '{}',
                        created_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );

                    CREATE UNIQUE INDEX IF NOT EXISTS idx_workflow_events_idem
                        ON workflow_events(idempotency_key) WHERE idempotency_key IS NOT NULL;
                    CREATE INDEX IF NOT EXISTS idx_workflow_events_case ON workflow_events(case_id, id DESC);
                    CREATE INDEX IF NOT EXISTS idx_workflow_events_type ON workflow_events(event_type, created_at DESC);

                    CREATE TABLE IF NOT EXISTS automation_policies (
                        policy_key TEXT PRIMARY KEY,
                        policy_value TEXT NOT NULL,
                        description TEXT DEFAULT '',
                        updated_by TEXT DEFAULT 'system',
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                    );
                    """
                )

                for col, cdef in [
                    ("auto_decision_code", "TEXT DEFAULT ''"),
                    ("auto_decision_reason", "TEXT DEFAULT ''"),
                    ("auto_decision_at", "TEXT DEFAULT ''"),
                    ("escalation_reasons_json", "TEXT DEFAULT '[]'"),
                    ("evidence_sufficiency_json", "TEXT DEFAULT '{}'"),
                    ("auto_evidence_requests_count", "INTEGER DEFAULT 0"),
                    ("auto_reinvestigations_count", "INTEGER DEFAULT 0"),
                    ("recommended_refund_amount", "TEXT DEFAULT ''"),
                    ("recommended_refund_policy", "TEXT DEFAULT ''"),
                    ("human_intervention_required", "INTEGER DEFAULT 0"),
                    ("automated_flow", "INTEGER DEFAULT 0"),
                ]:
                    _add_column_if_missing(conn, "cases", col, cdef)

                _add_column_if_missing(conn, "investigation_jobs", "trigger_source", "TEXT DEFAULT 'manual'")

                default_policies = [
                    ("automation_enabled", "true", "Master switch to pause/resume autonomous complaint processing."),
                    ("auto_activate_consumers", "true", "Automatically activate validated consumer registrations without manual admin approval."),
                    ("auto_queue_investigation", "true", "Automatically queue 11-stage investigation immediately upon complaint submission."),
                    ("auto_request_evidence", "true", "Automatically move cases with insufficient evidence to Needs More Evidence and notify consumers."),
                    ("auto_reinvestigate_on_upload", "true", "Automatically queue a fresh investigation when consumers upload non-duplicate additional evidence."),
                    ("auto_propose_resolution", "true", "Automatically propose eligible routine resolutions without manual admin intervention."),
                    ("auto_close_on_accept", "true", "Automatically close internal complaint review when consumer accepts an eligible proposed resolution."),
                    ("max_auto_evidence_requests", "2", "Maximum automatic additional evidence requests before escalating to human review."),
                    ("max_auto_reinvestigations", "2", "Maximum automatic reinvestigations before escalating unresolved cases to human review."),
                    ("escalation_risk_threshold", "70", "Risk score threshold at or above which human review escalation is mandatory."),
                    ("escalate_on_symptoms", "true", "Escalate complaints reporting serious health symptoms immediately."),
                    ("escalate_on_contradictions", "true", "Escalate complaints with significant evidence contradictions."),
                    ("escalate_on_uncertain_translation_if_decisive", "true", "Escalate when translation uncertainty could alter safety/decision facts."),
                    ("escalate_on_rejected_resolution", "true", "Route consumer-rejected resolutions to human administrator review."),
                    ("escalate_on_failed_jobs", "2", "Escalate after repeated failed investigation jobs."),
                ]
                for pkey, pval, pdesc in default_policies:
                    conn.execute(
                        "INSERT OR IGNORE INTO automation_policies (policy_key, policy_value, description, updated_by) VALUES (?, ?, ?, 'system')",
                        (pkey, pval, pdesc),
                    )

                conn.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (6, 'autonomous_orchestration_and_policies')"
                )

            # Optional env-configured admin bootstrap ONLY if configured and no admin exists yet
            admin_exists = conn.execute("SELECT 1 FROM users WHERE role = 'admin'").fetchone()
            if not admin_exists and Config.ADMIN_BOOTSTRAP_ID and Config.ADMIN_BOOTSTRAP_PASSWORD:
                existing_same = conn.execute("SELECT id FROM users WHERE id = ?", (Config.ADMIN_BOOTSTRAP_ID,)).fetchone()
                pw_hash = generate_password_hash(Config.ADMIN_BOOTSTRAP_PASSWORD)
                if existing_same:
                    conn.execute(
                        "UPDATE users SET role = 'admin', status = 'Active', password = ? WHERE id = ?",
                        (pw_hash, Config.ADMIN_BOOTSTRAP_ID),
                    )
                else:
                    conn.execute(
                        "INSERT INTO users (id, name, email, phone, password, status, role) VALUES (?, ?, ?, ?, ?, 'Active', 'admin')",
                        (
                            Config.ADMIN_BOOTSTRAP_ID,
                            Config.ADMIN_BOOTSTRAP_NAME,
                            Config.ADMIN_BOOTSTRAP_EMAIL,
                            "0000000000",
                            pw_hash,
                        ),
                    )

            conn.commit()
        finally:
            conn.close()
