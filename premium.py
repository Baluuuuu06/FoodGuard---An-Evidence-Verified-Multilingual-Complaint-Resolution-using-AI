"""Local Premium review server. Use Ctrl+C to stop."""
import os
import secrets
import socket
from pathlib import Path

root = Path(__file__).resolve().parent
data = root / "premium-local"
os.environ.update(
    FOODGUARD_DB_PATH=str(data / "preview.db"),
    FOODGUARD_UPLOAD_DIR=str(data / "uploads"),
    FOODGUARD_HOST="127.0.0.1",
    FOODGUARD_PORT="5310",
    FOODGUARD_SECRET_KEY=secrets.token_hex(32),
    FOODGUARD_ADMIN_ID="",
    FOODGUARD_ADMIN_PASSWORD="",
)
if __name__ == "__main__":
    with socket.socket() as check:
        check.bind(("127.0.0.1", 5310))
    from backend.app import create_app
    application = create_app()
    application.config.update(SESSION_COOKIE_NAME="foodguard31_review")
    application.run(host="127.0.0.1", port=5310, debug=False, use_reloader=False)

