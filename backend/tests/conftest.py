"""Pytest fixtures providing isolated temp SQLite DB and uploads directory."""
import shutil
from pathlib import Path
import pytest

from backend.app import create_app
from backend.config import Config
from backend.models.database import run_migrations


@pytest.fixture()
def isolated_env(tmp_path):
    orig_db = Config.DB_PATH
    orig_up = Config.UPLOAD_DIR
    db_path = tmp_path / "test_foodguard.db"
    up_dir = tmp_path / "uploads"
    up_dir.mkdir(parents=True, exist_ok=True)

    app = create_app(
        test_config={
            "DB_PATH": db_path,
            "UPLOAD_DIR": up_dir,
            "TESTING": True,
        },
        start_worker=False,
    )
    app.config["TESTING"] = True
    yield app, db_path, up_dir

    from backend.services.worker_service import worker_instance
    worker_instance.stop()
    Config.DB_PATH = orig_db
    Config.UPLOAD_DIR = orig_up


@pytest.fixture()
def client_with_csrf(isolated_env):
    app, db_path, up_dir = isolated_env
    client = app.test_client()

    def get_csrf():
        resp = client.get("/api/auth/session")
        return resp.get_json()["csrfToken"]

    return client, get_csrf, app, db_path, up_dir


def auth_headers(csrf_token: str) -> dict:
    return {"X-CSRF-Token": csrf_token}
