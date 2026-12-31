"""Security, RBAC, session invalidation, rate limiting, CSRF, and upload safety tests."""
import shutil
from pathlib import Path

from backend.config import Config
from backend.middleware.security import sanitize_csv_cell
from backend.models.database import get_connection, run_migrations
from backend.tests.conftest import auth_headers


def test_admin_setup_consumer_lifecycle_and_suspension(client_with_csrf):
    client, get_csrf, _app, _db, _up = client_with_csrf
    csrf = get_csrf()

    # 1. Admin setup only succeeds when 0 admins exist
    r = client.post(
        "/api/auth/admin/setup",
        json={
            "uid": "admin1",
            "name": "Lead Admin",
            "email": "admin@foodguard.edu",
            "password": "StrongAdminPassword!123",
            "confirm": "StrongAdminPassword!123",
        },
        headers=auth_headers(csrf),
    )
    assert r.status_code == 201

    # Second setup attempt must be forbidden
    csrf = get_csrf()
    r2 = client.post(
        "/api/auth/admin/setup",
        json={
            "uid": "admin2",
            "name": "Rogue",
            "email": "rogue@evil.com",
            "password": "StrongAdminPassword!123",
            "confirm": "StrongAdminPassword!123",
        },
        headers=auth_headers(csrf),
    )
    assert r2.status_code == 403
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    # 2. Consumer registration allows non-Gmail providers and auto-activates by default policy
    csrf = get_csrf()
    reg = client.post(
        "/api/auth/register",
        json={
            "uid": "consumer_edu",
            "name": "Test Consumer",
            "email": "student@sacet.ac.in",
            "phone": "9876543210",
            "password": "ConsumerPass!99",
            "confirm": "ConsumerPass!99",
        },
        headers=auth_headers(csrf),
    )
    assert reg.status_code == 201
    assert reg.get_json()["status"] == "Active"

    # 3. When auto-activation is disabled by admin policy, new users start Pending and cannot sign in
    csrf = get_csrf()
    client.post(
        "/api/auth/login",
        json={"uid": "admin1", "password": "StrongAdminPassword!123", "portal": "admin"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.put(
        "/api/admin/automation/policies",
        json={"policies": {"auto_activate_consumers": False}},
        headers=auth_headers(csrf),
    )
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    csrf = get_csrf()
    reg_pend = client.post(
        "/api/auth/register",
        json={
            "uid": "consumer_pending",
            "name": "Pending Consumer",
            "email": "pending@sacet.ac.in",
            "phone": "9876543211",
            "password": "ConsumerPass!99",
            "confirm": "ConsumerPass!99",
        },
        headers=auth_headers(csrf),
    )
    assert reg_pend.status_code == 201
    assert reg_pend.get_json()["status"] == "Pending"

    login_pending = client.post(
        "/api/auth/login",
        json={"uid": "consumer_pending", "password": "ConsumerPass!99", "portal": "user"},
        headers=auth_headers(csrf),
    )
    assert login_pending.status_code == 403

    # 4. Admin activates consumer & restores auto_activate policy
    client.post(
        "/api/auth/login",
        json={"uid": "admin1", "password": "StrongAdminPassword!123", "portal": "admin"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    act = client.post(
        "/api/admin/users/consumer_edu/status",
        json={"status": "Active", "reason": "Verified student"},
        headers=auth_headers(csrf),
    )
    assert act.status_code == 200
    client.put(
        "/api/admin/automation/policies",
        json={"policies": {"auto_activate_consumers": True}},
        headers=auth_headers(csrf),
    )
    lo_res = client.post("/api/auth/logout", headers=auth_headers(csrf))
    assert lo_res.status_code == 200
    # Use fresh CSRF token returned directly by logout (no extra /session roundtrip)
    csrf = lo_res.get_json()["csrfToken"]

    # 5. Consumer signs in and accesses dashboard
    ok_login = client.post(
        "/api/auth/login",
        json={"uid": "consumer_edu", "password": "ConsumerPass!99", "portal": "user"},
        headers=auth_headers(csrf),
    )
    assert ok_login.status_code == 200
    assert client.get("/api/consumer/dashboard").status_code == 200

    # 6. Admin suspends user in separate client -> consumer's existing session must be blocked immediately
    admin_client = _app.test_client()
    a_csrf = admin_client.get("/api/auth/session").get_json()["csrfToken"]
    admin_client.post(
        "/api/auth/login",
        json={"uid": "admin1", "password": "StrongAdminPassword!123", "portal": "admin"},
        headers=auth_headers(a_csrf),
    )
    a_csrf = admin_client.get("/api/auth/session").get_json()["csrfToken"]
    susp = admin_client.post(
        "/api/admin/users/consumer_edu/status",
        json={"status": "Suspended", "reason": "Policy review"},
        headers=auth_headers(a_csrf),
    )
    assert susp.status_code == 200

    # Consumer's active cookie session must now fail with 401
    assert client.get("/api/consumer/dashboard").status_code == 401


def test_csrf_rate_limit_and_magic_byte_upload_protection(client_with_csrf):
    client, get_csrf, _app, _db, _up = client_with_csrf
    csrf = get_csrf()

    # CSRF missing -> 403
    no_csrf = client.post("/api/auth/register", json={"uid": "abc"})
    assert no_csrf.status_code == 403

    # Setup admin & user
    client.post(
        "/api/auth/admin/setup",
        json={"uid": "adm", "name": "Adm", "email": "adm@test.org", "password": "AdminPassword!1", "confirm": "AdminPassword!1"},
        headers=auth_headers(csrf),
    )
    csrf = get_csrf()
    client.post(
        "/api/auth/register",
        json={"uid": "user_one", "name": "U1", "email": "u1@outlook.com", "phone": "9998887776", "password": "UserPass!123", "confirm": "UserPass!123"},
        headers=auth_headers(csrf),
    )
    client.post("/api/admin/users/user_one/status", json={"status": "Active"}, headers=auth_headers(csrf))
    client.post("/api/auth/logout", headers=auth_headers(csrf))

    # Login rate limiting after repeated failures
    csrf = get_csrf()
    for _ in range(Config.LOGIN_RATE_LIMIT):
        client.post("/api/auth/login", json={"uid": "user_one", "password": "wrong"}, headers=auth_headers(csrf))
    limited = client.post("/api/auth/login", json={"uid": "user_one", "password": "wrong"}, headers=auth_headers(csrf))
    assert limited.status_code == 429

    # Malicious spoofed PNG (HTML payload renamed to .png) rejected
    client2 = _app.test_client()
    c2_csrf = client2.get("/api/auth/session").get_json()["csrfToken"]
    r_u2 = client2.post(
        "/api/auth/register",
        json={"uid": "user_two", "name": "U2", "email": "u2@yahoo.com", "phone": "9998887775", "password": "UserPass!123", "confirm": "UserPass!123"},
        headers=auth_headers(c2_csrf),
    )
    assert r_u2.status_code == 201
    adm2 = _app.test_client()
    ac = adm2.get("/api/auth/session").get_json()["csrfToken"]
    adm2.post("/api/auth/login", json={"uid": "adm", "password": "AdminPassword!1"}, headers=auth_headers(ac))
    ac = adm2.get("/api/auth/session").get_json()["csrfToken"]
    act2 = adm2.post("/api/admin/users/user_two/status", json={"status": "Active"}, headers=auth_headers(ac))
    assert act2.status_code == 200

    l2 = client2.post("/api/auth/login", json={"uid": "user_two", "password": "UserPass!123"}, headers=auth_headers(c2_csrf))
    assert l2.status_code == 200
    c2_csrf = client2.get("/api/auth/session").get_json()["csrfToken"]

    import io
    bad_upload = client2.post(
        "/api/consumer/cases",
        data={
            "product": "Milk",
            "description": "Spoiled milk",
            "evidence": (io.BytesIO(b"<script>alert(1)</script>"), "spoofed.png"),
        },
        headers=auth_headers(c2_csrf),
        content_type="multipart/form-data",
    )
    assert bad_upload.status_code == 400


def test_csv_formula_injection_and_legacy_db_migration(tmp_path):
    assert sanitize_csv_cell("=CMD|'/C calc'!A0") == "'=CMD|'/C calc'!A0"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2+3") == "'-2+3"
    assert sanitize_csv_cell("@SUM(1,2)") == "'@SUM(1,2)"
    assert sanitize_csv_cell("\t=1") == "'\t=1"
    assert sanitize_csv_cell("\nplain text") == "'\nplain text"
    assert sanitize_csv_cell(" \n=1") == "' \n=1"
    assert sanitize_csv_cell("normal text") == "normal text"

    # Non-destructive migration check on a copy of the original pre-upgrade DB (fallback to live DB)
    root_dir = Path(__file__).resolve().parent.parent.parent
    backup_legacy = root_dir / "backups" / "pre_upgrade" / "foodguard.db"
    orig_db = backup_legacy if backup_legacy.is_file() else (root_dir / "foodguard.db")
    if orig_db.is_file():
        db_copy = tmp_path / "migrated_copy.db"
        shutil.copy2(orig_db, db_copy)
        run_migrations(db_copy)
        with get_connection(db_copy) as conn:
            users = {r["id"] for r in conn.execute("SELECT id FROM users").fetchall()}
            cases = conn.execute("SELECT id, tracking_id FROM cases").fetchall()
            evs = conn.execute("SELECT id FROM evidence").fetchall()
            assert "santoshi" in users
            assert "23F01A05D9" in users
            assert len(cases) >= 3
            assert all(c["tracking_id"] for c in cases)
            assert len(evs) >= (4 if orig_db == backup_legacy else 1)
