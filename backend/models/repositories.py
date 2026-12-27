"""Clean repository layer encapsulating all SQLite data access."""
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.models.database import get_connection, transaction, utc_now_iso


def _rows_to_dicts(rows) -> List[Dict[str, Any]]:
    return [dict(r) for r in rows]


class UserRepository:
    @staticmethod
    def get_by_id(uid: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
            return dict(row) if row else None

    @staticmethod
    def get_by_email(email: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
            return dict(row) if row else None

    @staticmethod
    def count_admins(db_path: Optional[Path] = None) -> int:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'admin'").fetchone()
            return int(row["cnt"]) if row else 0

    @staticmethod
    def create_user(
        uid: str,
        name: str,
        email: str,
        phone: str,
        password_hash: str,
        role: str = "user",
        status: str = "Pending",
        db_path: Optional[Path] = None,
    ) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO users (id, name, email, phone, password, status, role, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (uid, name, email.lower(), phone, password_hash, status, role, now, now),
            )

    @staticmethod
    def list_users(
        status: Optional[str] = None,
        role: Optional[str] = None,
        search: str = "",
        db_path: Optional[Path] = None,
    ) -> List[Dict[str, Any]]:
        clauses = ["1=1"]
        params: List[Any] = []
        if status:
            clauses.append("u.status = ?")
            params.append(status)
        if role:
            clauses.append("u.role = ?")
            params.append(role)
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(u.id LIKE ? OR u.name LIKE ? OR u.email LIKE ? OR u.phone LIKE ?)")
            params.extend([like, like, like, like])
        sql = f"""
            SELECT u.id, u.name, u.email, u.phone, u.status, u.role, u.created_at, u.updated_at,
                   u.language_pref, u.theme_pref, u.last_login_at, u.status_reason,
                   (SELECT COUNT(*) FROM cases c WHERE c.owner = u.id) AS complaint_count
            FROM users u
            WHERE {' AND '.join(clauses)}
            ORDER BY u.created_at DESC, u.id ASC
        """
        with get_connection(db_path) as conn:
            return _rows_to_dicts(conn.execute(sql, params).fetchall())

    @staticmethod
    def update_status(uid: str, status: str, reason: str = "", db_path: Optional[Path] = None) -> bool:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            cur = conn.execute(
                "UPDATE users SET status = ?, status_reason = ?, updated_at = ? WHERE id = ?",
                (status, reason, now, uid),
            )
            return cur.rowcount > 0

    @staticmethod
    def update_profile(
        uid: str,
        name: str,
        phone: str,
        language_pref: str = "en",
        theme_pref: str = "light",
        notify_prefs: Optional[Dict[str, Any]] = None,
        avatar_url: Optional[str] = None,
        db_path: Optional[Path] = None,
    ) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            if notify_prefs is not None and avatar_url is not None:
                conn.execute(
                    """
                    UPDATE users
                    SET name = ?, phone = ?, language_pref = ?, theme_pref = ?,
                        notify_prefs = ?, avatar_url = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (name, phone, language_pref, theme_pref, json.dumps(notify_prefs), avatar_url, now, uid),
                )
            elif notify_prefs is not None:
                conn.execute(
                    """
                    UPDATE users
                    SET name = ?, phone = ?, language_pref = ?, theme_pref = ?,
                        notify_prefs = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (name, phone, language_pref, theme_pref, json.dumps(notify_prefs), now, uid),
                )
            else:
                conn.execute(
                    """
                    UPDATE users
                    SET name = ?, phone = ?, language_pref = ?, theme_pref = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (name, phone, language_pref, theme_pref, now, uid),
                )

    @staticmethod
    def update_password(uid: str, new_hash: str, must_change: int = 0, db_path: Optional[Path] = None) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                "UPDATE users SET password = ?, must_change_password = ?, updated_at = ? WHERE id = ?",
                (new_hash, must_change, now, uid),
            )

    @staticmethod
    def touch_login(uid: str, db_path: Optional[Path] = None) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, uid))


class CaseRepository:
    @staticmethod
    def create_case(data: Dict[str, Any], db_path: Optional[Path] = None) -> int:
        now = utc_now_iso()
        idem = data.get("idempotency_key") or None
        with transaction(db_path) as conn:
            if idem:
                existing = conn.execute(
                    "SELECT id FROM cases WHERE owner = ? AND idempotency_key = ?",
                    (data["owner"], idem),
                ).fetchone()
                if existing:
                    return int(existing["id"])

            cur = conn.execute(
                """
                INSERT INTO cases (
                    owner, description, product, status, risk, report, feedback, created,
                    brand, category, batch_number, purchase_date, mfg_date, expiry_date,
                    seller_name, purchase_location, symptoms, language, detected_language,
                    translated_description, translation_status, priority, idempotency_key, updated_at
                ) VALUES (?, ?, ?, ?, 'Unassessed', '', '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["owner"],
                    data["description"],
                    data["product"],
                    data.get("status", "Submitted"),
                    now,
                    data.get("brand", ""),
                    data.get("category", "Other"),
                    data.get("batch_number", ""),
                    data.get("purchase_date", ""),
                    data.get("mfg_date", ""),
                    data.get("expiry_date", ""),
                    data.get("seller_name", ""),
                    data.get("purchase_location", ""),
                    data.get("symptoms", ""),
                    data.get("language", "auto"),
                    data.get("detected_language", "en"),
                    data.get("translated_description", ""),
                    data.get("translation_status", "not_needed"),
                    data.get("priority", "Normal"),
                    idem,
                    now,
                ),
            )
            cid = int(cur.lastrowid)
            tracking_id = f"FG-2026-{cid:04d}"
            conn.execute("UPDATE cases SET tracking_id = ? WHERE id = ?", (tracking_id, cid))
            conn.execute(
                """
                INSERT INTO case_status_history (case_id, old_status, new_status, changed_by, remarks, created_at)
                VALUES (?, '', ?, ?, 'Complaint submitted', ?)
                """,
                (cid, data.get("status", "Submitted"), data["owner"], now),
            )
            return cid

    @staticmethod
    def get_by_id(cid: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT * FROM cases WHERE id = ?", (cid,)).fetchone()
            return dict(row) if row else None

    @staticmethod
    def list_cases(
        owner: Optional[str] = None,
        status: Optional[str] = None,
        risk: Optional[str] = None,
        category: Optional[str] = None,
        language: Optional[str] = None,
        search: str = "",
        sort: str = "newest",
        page: int = 1,
        per_page: int = 20,
        db_path: Optional[Path] = None,
    ) -> Tuple[List[Dict[str, Any]], int]:
        clauses = ["1=1"]
        params: List[Any] = []
        if owner:
            clauses.append("c.owner = ?")
            params.append(owner)
        if status:
            clauses.append("c.status = ?")
            params.append(status)
        if risk:
            clauses.append("c.risk = ?")
            params.append(risk)
        if category:
            clauses.append("c.category = ?")
            params.append(category)
        if language:
            clauses.append("c.detected_language = ?")
            params.append(language)
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(CAST(c.id AS TEXT) LIKE ? OR c.tracking_id LIKE ? OR c.product LIKE ? OR c.description LIKE ? OR c.brand LIKE ? OR c.owner LIKE ?)"
            )
            params.extend([like, like, like, like, like, like])

        order_map = {
            "newest": "c.id DESC",
            "oldest": "c.id ASC",
            "risk_high": "c.risk_score DESC, c.id DESC",
            "updated": "c.updated_at DESC, c.id DESC",
        }
        order_sql = order_map.get(sort, "c.id DESC")
        where_sql = " AND ".join(clauses)

        with get_connection(db_path) as conn:
            total = int(
                conn.execute(f"SELECT COUNT(*) AS cnt FROM cases c WHERE {where_sql}", params).fetchone()["cnt"]
            )
            offset = max(0, (page - 1) * per_page)
            sql = f"""
                SELECT c.*,
                    (SELECT COUNT(*) FROM evidence e WHERE e.case_id = c.id) AS evidence_count,
                    (SELECT status FROM investigation_jobs j WHERE j.case_id = c.id ORDER BY j.id DESC LIMIT 1) AS latest_job_status,
                    (SELECT progress_pct FROM investigation_jobs j WHERE j.case_id = c.id ORDER BY j.id DESC LIMIT 1) AS latest_job_progress
                FROM cases c
                WHERE {where_sql}
                ORDER BY {order_sql}
                LIMIT ? OFFSET ?
            """
            items = _rows_to_dicts(conn.execute(sql, [*params, per_page, offset]).fetchall())
            return items, total

    @staticmethod
    def update_status(
        cid: int,
        new_status: str,
        changed_by: str,
        remarks: str = "",
        priority: Optional[str] = None,
        assigned_to: Optional[str] = None,
        db_path: Optional[Path] = None,
    ) -> bool:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            existing = conn.execute("SELECT status, priority, assigned_to FROM cases WHERE id = ?", (cid,)).fetchone()
            if not existing:
                return False
            old_status = existing["status"]
            next_priority = priority if priority is not None else existing["priority"]
            next_assignee = assigned_to if assigned_to is not None else existing["assigned_to"]
            conn.execute(
                "UPDATE cases SET status = ?, priority = ?, assigned_to = ?, updated_at = ? WHERE id = ?",
                (new_status, next_priority, next_assignee, now, cid),
            )
            if old_status != new_status or remarks:
                conn.execute(
                    """
                    INSERT INTO case_status_history (case_id, old_status, new_status, changed_by, remarks, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (cid, old_status, new_status, changed_by, remarks, now),
                )
            return True

    @staticmethod
    def get_status_history(cid: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute(
                    "SELECT * FROM case_status_history WHERE case_id = ? ORDER BY id ASC", (cid,)
                ).fetchall()
            )


class EvidenceRepository:
    @staticmethod
    def add_evidence(
        case_id: int,
        name: str,
        stored_path: str,
        digest: str,
        mime_type: str,
        file_size: int,
        evidence_type: str,
        perceptual_hash: str = "",
        db_path: Optional[Path] = None,
    ) -> int:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO evidence (
                    case_id, name, path, digest, mime_type, file_size, evidence_type,
                    perceptual_hash, extraction_status, verification_status, uploaded_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Uploaded', 'Pending Review', ?, ?)
                """,
                (case_id, name, stored_path, digest, mime_type, file_size, evidence_type, perceptual_hash, now, now),
            )
            return int(cur.lastrowid)

    @staticmethod
    def get_by_id(eid: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT * FROM evidence WHERE id = ?", (eid,)).fetchone()
            return dict(row) if row else None

    @staticmethod
    def list_for_case(case_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute("SELECT * FROM evidence WHERE case_id = ? ORDER BY id ASC", (case_id,)).fetchall()
            )

    @staticmethod
    def list_all(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute(
                    """
                    SELECT e.*, c.product, c.owner, c.tracking_id
                    FROM evidence e
                    LEFT JOIN cases c ON c.id = e.case_id
                    ORDER BY e.id DESC
                    """
                ).fetchall()
            )

    @staticmethod
    def update_extraction(
        eid: int,
        status: str,
        extracted_text: str,
        metadata: Dict[str, Any],
        extractor_version: str,
        perceptual_hash: str = "",
        db_path: Optional[Path] = None,
    ) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                """
                UPDATE evidence
                SET extraction_status = ?, extracted_text = ?, extracted_metadata_json = ?,
                    extractor_version = ?, perceptual_hash = COALESCE(NULLIF(?, ''), perceptual_hash),
                    updated_at = ?
                WHERE id = ?
                """,
                (status, extracted_text, json.dumps(metadata, ensure_ascii=False), extractor_version, perceptual_hash, now, eid),
            )

    @staticmethod
    def update_verification(
        eid: int,
        verification_status: str,
        verified_by: str,
        notes: str = "",
        db_path: Optional[Path] = None,
    ) -> bool:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            cur = conn.execute(
                """
                UPDATE evidence
                SET verification_status = ?, verified_by = ?, verification_notes = ?, updated_at = ?
                WHERE id = ?
                """,
                (verification_status, verified_by, notes, now, eid),
            )
            return cur.rowcount > 0

    @staticmethod
    def get_cached_extraction(digest: str, extractor_version: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute(
                "SELECT * FROM evidence_extraction_cache WHERE digest = ? AND extractor_version = ?",
                (digest, extractor_version),
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def save_cached_extraction(
        digest: str,
        extractor_version: str,
        mime_type: str,
        extracted_text: str,
        metadata: Dict[str, Any],
        perceptual_hash: str = "",
        db_path: Optional[Path] = None,
    ) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO evidence_extraction_cache
                (digest, extractor_version, mime_type, extracted_text, metadata_json, perceptual_hash, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (digest, extractor_version, mime_type, extracted_text, json.dumps(metadata, ensure_ascii=False), perceptual_hash, now),
            )


class JobRepository:
    @staticmethod
    def enqueue_investigation(
        case_id: int,
        triggered_by: str,
        trigger_source: str = "manual:admin",
        db_path: Optional[Path] = None,
    ) -> Tuple[int, bool]:
        """Create a queued job unless an active Queued/Running job already exists for this case."""
        now = utc_now_iso()
        with transaction(db_path) as conn:
            active = conn.execute(
                "SELECT id FROM investigation_jobs WHERE case_id = ? AND status IN ('Queued', 'Running') ORDER BY id DESC LIMIT 1",
                (case_id,),
            ).fetchone()
            if active:
                return int(active["id"]), False
            cur = conn.execute(
                """
                INSERT INTO investigation_jobs (case_id, triggered_by, trigger_source, status, current_stage, progress_pct, created_at, updated_at)
                VALUES (?, ?, ?, 'Queued', 'Queued', 0, ?, ?)
                """,
                (case_id, triggered_by, trigger_source, now, now),
            )
            return int(cur.lastrowid), True

    @staticmethod
    def get_job(job_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute("SELECT * FROM investigation_jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    @staticmethod
    def get_latest_for_case(case_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            row = conn.execute(
                "SELECT * FROM investigation_jobs WHERE case_id = ? ORDER BY id DESC LIMIT 1", (case_id,)
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def list_jobs(limit: int = 50, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute(
                    """
                    SELECT j.*, c.product, c.tracking_id
                    FROM investigation_jobs j
                    LEFT JOIN cases c ON c.id = j.case_id
                    ORDER BY j.id DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
            )


class NotificationRepository:
    @staticmethod
    def notify(
        user_id: str,
        title: str,
        message: str,
        category: str = "info",
        case_id: Optional[int] = None,
        db_path: Optional[Path] = None,
    ) -> int:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO notifications (user_id, title, message, category, case_id, is_read, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (user_id, title, message, category, case_id, now),
            )
            return int(cur.lastrowid)

    @staticmethod
    def list_for_user(user_id: str, limit: int = 50, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute(
                    "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?",
                    (user_id, limit),
                ).fetchall()
            )

    @staticmethod
    def unread_count(user_id: str, db_path: Optional[Path] = None) -> int:
        with get_connection(db_path) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
                (user_id,),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    @staticmethod
    def mark_read(user_id: str, notification_id: Optional[int] = None, db_path: Optional[Path] = None) -> None:
        with transaction(db_path) as conn:
            if notification_id is None:
                conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
            else:
                conn.execute(
                    "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
                    (notification_id, user_id),
                )


class AuditRepository:
    @staticmethod
    def record(
        actor_id: str,
        actor_role: str,
        action: str,
        target_type: str = "",
        target_id: str = "",
        details: Optional[Dict[str, Any]] = None,
        ip_address: str = "",
        db_path: Optional[Path] = None,
    ) -> None:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (actor_id, actor_role, action, target_type, target_id, details_json, ip_address, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    actor_id,
                    actor_role,
                    action,
                    target_type,
                    str(target_id),
                    json.dumps(details or {}, ensure_ascii=False),
                    ip_address,
                    now,
                ),
            )

    @staticmethod
    def list_recent(limit: int = 100, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            return _rows_to_dicts(
                conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            )


def _coerce_policy_val(raw: str) -> Any:
    val = str(raw).strip()
    if val.lower() == "true":
        return True
    if val.lower() == "false":
        return False
    try:
        return int(val)
    except ValueError:
        return val


class PolicyRepository:
    DEFAULTS: Dict[str, Any] = {
        "automation_enabled": True,
        "auto_activate_consumers": True,
        "auto_queue_investigation": True,
        "auto_request_evidence": True,
        "auto_reinvestigate_on_upload": True,
        "auto_propose_resolution": True,
        "auto_close_on_accept": True,
        "max_auto_evidence_requests": 2,
        "max_auto_reinvestigations": 2,
        "escalation_risk_threshold": 70,
        "escalate_on_symptoms": True,
        "escalate_on_contradictions": True,
        "escalate_on_uncertain_translation_if_decisive": True,
        "escalate_on_rejected_resolution": True,
        "escalate_on_failed_jobs": 2,
    }

    @staticmethod
    def get_all(db_path: Optional[Path] = None) -> Dict[str, Any]:
        merged = dict(PolicyRepository.DEFAULTS)
        with get_connection(db_path) as conn:
            rows = conn.execute("SELECT policy_key, policy_value FROM automation_policies").fetchall()
            for r in rows:
                merged[r["policy_key"]] = _coerce_policy_val(r["policy_value"])
        return merged

    @staticmethod
    def list_detailed(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            rows = _rows_to_dicts(conn.execute("SELECT * FROM automation_policies ORDER BY policy_key ASC").fetchall())
        for r in rows:
            r["parsed_value"] = _coerce_policy_val(r["policy_value"])
        return rows

    @staticmethod
    def set_policy(key: str, value: Any, updated_by: str = "admin", db_path: Optional[Path] = None) -> Dict[str, Any]:
        if isinstance(value, bool):
            serialized = "true" if value else "false"
        else:
            serialized = str(value).strip()
        now = utc_now_iso()
        with transaction(db_path) as conn:
            conn.execute(
                """
                INSERT INTO automation_policies (policy_key, policy_value, updated_by, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(policy_key) DO UPDATE SET
                    policy_value = excluded.policy_value,
                    updated_by = excluded.updated_by,
                    updated_at = excluded.updated_at
                """,
                (key, serialized, updated_by, now),
            )
        return PolicyRepository.get_all(db_path)


class WorkflowEventRepository:
    @staticmethod
    def record(
        event_type: str,
        case_id: Optional[int] = None,
        user_id: str = "",
        actor: str = "system",
        idempotency_key: Optional[str] = None,
        status: str = "Processed",
        decision_code: str = "",
        reason: str = "",
        payload: Optional[Dict[str, Any]] = None,
        db_path: Optional[Path] = None,
    ) -> Tuple[int, bool]:
        now = utc_now_iso()
        with transaction(db_path) as conn:
            if idempotency_key:
                existing = conn.execute(
                    "SELECT id FROM workflow_events WHERE idempotency_key = ?", (idempotency_key,)
                ).fetchone()
                if existing:
                    return int(existing["id"]), False
            cur = conn.execute(
                """
                INSERT INTO workflow_events (
                    event_type, case_id, user_id, actor, idempotency_key,
                    status, decision_code, reason, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_type,
                    case_id,
                    user_id,
                    actor,
                    idempotency_key,
                    status,
                    decision_code,
                    reason,
                    json.dumps(payload or {}, ensure_ascii=False),
                    now,
                ),
            )
            return int(cur.lastrowid), True

    @staticmethod
    def list_recent(limit: int = 40, case_id: Optional[int] = None, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
        with get_connection(db_path) as conn:
            if case_id is not None:
                return _rows_to_dicts(
                    conn.execute(
                        "SELECT * FROM workflow_events WHERE case_id = ? ORDER BY id DESC LIMIT ?",
                        (case_id, limit),
                    ).fetchall()
                )
            return _rows_to_dicts(
                conn.execute("SELECT * FROM workflow_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            )
