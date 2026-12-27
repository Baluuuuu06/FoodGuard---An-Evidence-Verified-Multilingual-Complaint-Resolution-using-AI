"""Modular Flask application factory for FoodGuard AI."""
import logging
from datetime import timedelta
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from backend.config import Config
from backend.middleware.auth import ensure_csrf_token, verify_csrf_token
from backend.models.database import run_migrations
from backend.routes.admin_routes import admin_bp
from backend.routes.assistant_routes import assistant_bp
from backend.routes.auth_routes import auth_bp
from backend.routes.consumer_routes import consumer_bp
from backend.routes.evidence_routes import evidence_bp
from backend.routes.system_routes import system_bp
from backend.services.worker_service import worker_instance

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(test_config: dict | None = None, start_worker: bool = True) -> Flask:
    if test_config:
        for k, v in test_config.items():
            setattr(Config, k, v)

    Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    run_migrations(Config.DB_PATH)

    static_folder = str(Config.FRONTEND_DIST_DIR) if Config.FRONTEND_DIST_DIR.exists() else None
    app = Flask(__name__, static_folder=static_folder, static_url_path="/")
    app.secret_key = Config.get_secret_key()
    app.config.update(
        MAX_CONTENT_LENGTH=Config.MAX_CONTENT_LENGTH,
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=Config.SESSION_LIFETIME_MINUTES),
        SESSION_REFRESH_EACH_REQUEST=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=(Config.ENV == "production"),
    )

    CORS(app, supports_credentials=True, origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:5000"])

    @app.before_request
    def csrf_and_security_guard():
        ensure_csrf_token()
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            # Exempt initial session-establishing endpoints only if CSRF header matches or session not yet set
            # Frontend fetches /api/auth/session first to obtain csrfToken; enforce CSRF when token is present in session
            if request.path.startswith("/api/") and not app.config.get("TESTING_DISABLE_CSRF"):
                if not verify_csrf_token():
                    return jsonify({"error": "Invalid or missing CSRF token. Refresh the page and try again."}), 403

    @app.after_request
    def add_security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(413)
    def payload_too_large(_e):
        return jsonify({"error": "File exceeds maximum allowed upload size."}), 413

    @app.errorhandler(500)
    def internal_error(_e):
        return jsonify({"error": "An internal server error occurred. Details have been logged."}), 500

    app.register_blueprint(auth_bp)
    app.register_blueprint(consumer_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(evidence_bp)
    app.register_blueprint(assistant_bp)
    app.register_blueprint(system_bp)

    # Serve institutional static assets (e.g., /static/logo.jpg)
    legacy_static = Path(__file__).resolve().parent.parent / "static"

    @app.get("/legacy-static/<path:filename>")
    def serve_legacy_static(filename: str):
        return send_from_directory(legacy_static, filename)

    # Serve React SPA in production
    @app.get("/")
    @app.get("/<path:path>")
    def serve_spa(path: str = ""):
        if path.startswith("api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        dist = Config.FRONTEND_DIST_DIR
        if dist.exists():
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and candidate.is_relative_to(dist.resolve()):
                return send_from_directory(dist, path)
            index_file = dist / "index.html"
            if index_file.is_file():
                return send_from_directory(dist, "index.html")
        return jsonify({
            "message": "FoodGuard AI backend is running. Build frontend (`cd frontend && npm run build`) or run Vite dev server on port 5173.",
            "health": "/api/health",
        })

    if start_worker:
        worker_instance.start()

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host=Config.HOST, port=Config.PORT, debug=False, use_reloader=False)
