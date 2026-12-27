"""Authentication, RBAC, CSRF protection, and login rate limiting."""
import secrets
from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Callable, Optional

from flask import g, jsonify, request, session

from backend.config import Config
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import UserRepository


def ensure_csrf_token() -> str:
    token = session.get("csrf")
    if not token:
        token = secrets.token_hex(24)
        session["csrf"] = token
    return token


def verify_csrf_token() -> bool:
    expected = session.get("csrf")
    if not expected:
        return False
    provided = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf")
        or (request.get_json(silent=True) or {}).get("csrf")
        or ""
    )
    if not isinstance(provided, str) or not provided:
        return False
    return secrets.compare_digest(provided, expected)


def get_client_ip() -> str:
    forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
    return forwarded or request.remote_addr or "127.0.0.1"


def check_rate_limit(identifier: str, ip_address: str) -> Optional[int]:
    """Return remaining cooldown seconds if rate-limited, else None."""
    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=Config.LOGIN_WINDOW_SECONDS)
    ).strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT attempted_at FROM login_attempts
            WHERE identifier = ? AND ip_address = ? AND success = 0 AND attempted_at >= ?
            ORDER BY id DESC
            """,
            (identifier.lower(), ip_address, cutoff),
        ).fetchall()
        if len(rows) >= Config.LOGIN_RATE_LIMIT:
            return Config.LOGIN_WINDOW_SECONDS
    return None


def record_login_attempt(identifier: str, ip_address: str, success: bool) -> None:
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            "INSERT INTO login_attempts (identifier, ip_address, success, attempted_at) VALUES (?, ?, ?, ?)",
            (identifier.lower(), ip_address, 1 if success else 0, now),
        )
        if success:
            conn.execute(
                "DELETE FROM login_attempts WHERE identifier = ? AND ip_address = ? AND success = 0",
                (identifier.lower(), ip_address),
            )


def load_current_user():
    """Load and validate current session user against database on every request."""
    g.current_user = None
    uid = session.get("uid")
    role = session.get("role")
    if not uid or not role:
        return None
    user = UserRepository.get_by_id(uid)
    if not user or user.get("status") != "Active" or user.get("role") != role:
        session.clear()
        return None
    g.current_user = user
    return user


def require_auth(fn: Callable):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = load_current_user()
        if not user:
            return jsonify({"error": "Authentication required or account is no longer active."}), 401
        return fn(*args, **kwargs)
    return wrapper


def require_role(role: str):
    def decorator(fn: Callable):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = load_current_user()
            if not user:
                return jsonify({"error": "Authentication required or account is no longer active."}), 401
            if user.get("role") != role:
                return jsonify({"error": "Insufficient permissions for this resource."}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
