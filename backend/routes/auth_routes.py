"""Authentication, admin bootstrap, registration, password management, and profile routes."""
from flask import Blueprint, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from backend.middleware.auth import (
    check_rate_limit,
    ensure_csrf_token,
    get_client_ip,
    load_current_user,
    record_login_attempt,
    require_auth,
)
from backend.middleware.security import EMAIL_REGEX, PHONE_REGEX, USER_ID_REGEX
from backend.models.repositories import AuditRepository, PolicyRepository, UserRepository
from backend.services.workflow_orchestrator import WorkflowOrchestrator

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _public_user(user: dict) -> dict:
    import json
    try:
        notify_prefs = json.loads(user.get("notify_prefs") or "{}")
    except Exception:
        notify_prefs = {"in_app": True, "status_updates": True, "evidence_updates": True}
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "phone": user["phone"],
        "role": user.get("role", "user"),
        "status": user.get("status", "Pending"),
        "language_pref": user.get("language_pref", "en"),
        "theme_pref": user.get("theme_pref", "light"),
        "notify_prefs": notify_prefs,
        "avatar_url": user.get("avatar_url", ""),
        "must_change_password": bool(user.get("must_change_password", 0)),
        "last_login_at": user.get("last_login_at", ""),
        "created_at": user.get("created_at", ""),
    }


@auth_bp.get("/session")
def get_session_state():
    user = load_current_user()
    csrf_token = ensure_csrf_token()
    admin_initialized = UserRepository.count_admins() > 0
    return jsonify({
        "authenticated": bool(user),
        "user": _public_user(user) if user else None,
        "csrfToken": csrf_token,
        "adminInitialized": admin_initialized,
    })


@auth_bp.post("/admin/setup")
def setup_initial_admin():
    """One-time secure administrator initialization when zero admins exist in the DB."""
    if UserRepository.count_admins() > 0:
        return jsonify({"error": "Administrator account is already initialized."}), 403

    data = request.get_json(silent=True) or {}
    uid = (data.get("uid") or "").strip()
    name = (data.get("name") or "FoodGuard Administrator").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "0000000000").strip()
    password = data.get("password") or ""
    confirm = data.get("confirm") or ""

    if not USER_ID_REGEX.fullmatch(uid):
        return jsonify({"error": "Administrator ID must be 3-40 alphanumeric/._- characters."}), 400
    if not name:
        return jsonify({"error": "Administrator name is required."}), 400
    if not EMAIL_REGEX.fullmatch(email):
        return jsonify({"error": "Enter a valid email address."}), 400
    if len(password) < 10:
        return jsonify({"error": "Initial administrator password must be at least 10 characters."}), 400
    if password != confirm:
        return jsonify({"error": "Passwords do not match."}), 400
    if UserRepository.get_by_id(uid) or UserRepository.get_by_email(email):
        return jsonify({"error": "User ID or email already exists."}), 409

    UserRepository.create_user(
        uid=uid,
        name=name,
        email=email,
        phone=phone,
        password_hash=generate_password_hash(password),
        role="admin",
        status="Active",
    )
    session.clear()
    session.permanent = True
    session["uid"] = uid
    session["role"] = "admin"
    csrf = ensure_csrf_token()
    AuditRepository.record(uid, "admin", "admin_initialized", "user", uid, ip_address=get_client_ip())
    user = UserRepository.get_by_id(uid)
    return jsonify({"message": "Administrator initialized successfully.", "user": _public_user(user), "csrfToken": csrf}), 201


@auth_bp.post("/register")
def register_consumer():
    data = request.get_json(silent=True) or {}
    uid = (data.get("uid") or "").strip()
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    confirm = data.get("confirm") or ""

    if not USER_ID_REGEX.fullmatch(uid):
        return jsonify({"error": "User ID must be 3-40 characters (letters, numbers, _, ., -)."}), 400
    if not name or len(name) < 2:
        return jsonify({"error": "Full name is required."}), 400
    if not EMAIL_REGEX.fullmatch(email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if not PHONE_REGEX.fullmatch(phone):
        return jsonify({"error": "Phone number must contain 10 to 15 digits."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters long."}), 400
    if password != confirm:
        return jsonify({"error": "Password and confirmation do not match."}), 400

    if UserRepository.get_by_id(uid) or UserRepository.get_by_email(email):
        return jsonify({"error": "User ID or email address is already registered."}), 409

    policy = PolicyRepository.get_all()
    auto_activate = bool(policy.get("automation_enabled", True) and policy.get("auto_activate_consumers", True))
    initial_status = "Active" if auto_activate else "Pending"

    UserRepository.create_user(
        uid=uid,
        name=name,
        email=email,
        phone=phone,
        password_hash=generate_password_hash(password),
        role="user",
        status=initial_status,
    )
    WorkflowOrchestrator.handle_consumer_registered(uid, email, auto_activate, get_client_ip())
    if auto_activate:
        return jsonify({
            "message": "Registration complete! Your account was automatically activated and is ready for sign-in.",
            "status": "Active",
            "auto_activated": True,
        }), 201
    return jsonify({
        "message": "Registration submitted successfully. An administrator must activate your account before sign-in.",
        "status": "Pending",
        "auto_activated": False,
    }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    uid = (data.get("uid") or "").strip()
    password = data.get("password") or ""
    expected_role = data.get("portal")  # optional 'admin' or 'user'
    ip = get_client_ip()

    if not uid or not password:
        return jsonify({"error": "User ID and password are required."}), 400

    cooldown = check_rate_limit(uid, ip)
    if cooldown:
        return jsonify({"error": "Too many failed login attempts. Please wait a few minutes and try again."}), 429

    user = UserRepository.get_by_id(uid) or UserRepository.get_by_email(uid)
    if not user or not check_password_hash(user["password"], password):
        record_login_attempt(uid, ip, False)
        return jsonify({"error": "Invalid user ID or password."}), 401

    if expected_role in {"admin", "user"} and user.get("role") != expected_role:
        record_login_attempt(uid, ip, False)
        return jsonify({"error": f"This account does not belong to the {expected_role} portal."}), 403

    status = user.get("status", "Pending")
    if status != "Active":
        return jsonify({
            "error": f"Account status is '{status}'. Contact an administrator for assistance.",
            "accountStatus": status,
        }), 403

    record_login_attempt(uid, ip, True)
    UserRepository.touch_login(user["id"])
    session.clear()
    session.permanent = True
    session["uid"] = user["id"]
    session["role"] = user["role"]
    csrf = ensure_csrf_token()
    AuditRepository.record(user["id"], user["role"], "login_success", "user", user["id"], ip_address=ip)
    return jsonify({"user": _public_user(user), "csrfToken": csrf})


@auth_bp.post("/logout")
def logout():
    uid = session.get("uid")
    role = session.get("role")
    if uid:
        AuditRepository.record(uid, role or "user", "logout", "user", uid, ip_address=get_client_ip())
    session.clear()
    csrf = ensure_csrf_token()
    return jsonify({"message": "Signed out successfully.", "csrfToken": csrf})


@auth_bp.post("/change-password")
@require_auth
def change_password():
    data = request.get_json(silent=True) or {}
    current_pw = data.get("currentPassword") or ""
    new_pw = data.get("newPassword") or ""
    confirm_pw = data.get("confirmPassword") or ""

    if not check_password_hash(g.current_user["password"], current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400
    if len(new_pw) < 8:
        return jsonify({"error": "New password must be at least 8 characters."}), 400
    if new_pw != confirm_pw:
        return jsonify({"error": "New passwords do not match."}), 400
    if current_pw == new_pw:
        return jsonify({"error": "New password must differ from current password."}), 400

    UserRepository.update_password(g.current_user["id"], generate_password_hash(new_pw), must_change=0)
    AuditRepository.record(
        g.current_user["id"], g.current_user["role"], "password_changed", "user", g.current_user["id"], ip_address=get_client_ip()
    )
    return jsonify({"message": "Password updated successfully."})


@auth_bp.get("/profile")
@require_auth
def get_profile():
    return jsonify({"user": _public_user(g.current_user)})


@auth_bp.put("/profile")
@require_auth
def update_profile():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    lang = (data.get("language_pref") or g.current_user.get("language_pref") or "en").strip()
    theme = (data.get("theme_pref") or g.current_user.get("theme_pref") or "light").strip()
    notify_prefs = data.get("notify_prefs")
    avatar_url = data.get("avatar_url")

    if not name or len(name) < 2:
        return jsonify({"error": "Name must be at least 2 characters."}), 400
    if not PHONE_REGEX.fullmatch(phone):
        return jsonify({"error": "Phone number must contain 10 to 15 digits."}), 400
    if lang not in {"en", "te", "hi"}:
        lang = "en"
    if theme not in {"light", "dark"}:
        theme = "light"
    if avatar_url is not None:
        avatar_url = str(avatar_url)[:200000] if str(avatar_url).startswith("data:image/") else ""

    UserRepository.update_profile(
        g.current_user["id"],
        name=name,
        phone=phone,
        language_pref=lang,
        theme_pref=theme,
        notify_prefs=notify_prefs if isinstance(notify_prefs, dict) else None,
        avatar_url=avatar_url,
    )
    updated = UserRepository.get_by_id(g.current_user["id"])
    return jsonify({"message": "Profile updated successfully.", "user": _public_user(updated)})
