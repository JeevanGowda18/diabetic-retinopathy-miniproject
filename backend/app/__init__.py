"""DR Vision AI backend — Flask application factory."""
import os
from pathlib import Path

from flask import Flask

from app.api.errors import error_response
from app.config import Config, config_by_name, ensure_directories
from app.db import db
from app.migrations import run_migrations

BACKEND_DIR = Path(__file__).resolve().parent


def create_app(config_name=None, register_cli=True):
    ensure_directories()
    app = Flask(__name__)

    # Resolve the configuration name. ``config_name`` may be a string key
    # (e.g. "development", "production") or None. Anything else is treated
    # as "development" to avoid AttributeError on non-string values.
    if config_name is None:
        config_name = "development"
    elif not isinstance(config_name, str):
        config_name = "development"

    app.config.from_object(config_by_name[config_name.lower()])
    app.config["SECRET_KEY"] = Config.SECRET_KEY

    if config_name.lower() == "production" and Config.SECRET_KEY in (
        "", "dev-secret-key-change-me", "change_me_to_a_random_string_at_least_32_characters",
    ):
        raise RuntimeError(
            "Refusing to start in production without a strong APP_SECRET_KEY. "
            "Set APP_SECRET_KEY in backend/.env."
        )

    db.init_app(app)

    # ---- Error handlers
    from app.api.errors import register_error_handlers
    register_error_handlers(app)

    # ---- Register blueprints
    from app.api.auth import bp as auth_bp
    from app.api.patients import bp as patients_bp
    from app.api.screenings import bp as screenings_bp
    from app.api.reports import bp as reports_bp
    from app.api.admin import bp as admin_bp
    from app.api.health import bp as health_bp
    from app.api.languages import bp as languages_bp
    from app.api.sync import bp as sync_bp
    from app.api.review import bp as review_bp
    from app.api.guidance import bp as guidance_bp
    from app.api.notifications import bp as notifications_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(patients_bp, url_prefix="/api/patients")
    app.register_blueprint(screenings_bp, url_prefix="/api/screenings")
    app.register_blueprint(reports_bp, url_prefix="/api/reports")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(health_bp, url_prefix="/api/health")
    app.register_blueprint(languages_bp, url_prefix="/api")
    app.register_blueprint(sync_bp, url_prefix="/api/sync")
    app.register_blueprint(review_bp, url_prefix="/api/review")
    app.register_blueprint(guidance_bp, url_prefix="/api/guidance")
    app.register_blueprint(notifications_bp, url_prefix="/api/notifications")

    # ---- CORS: allow the frontend origin
    _setup_cors(app)

    # ---- Static file serving for uploads/gradcam/reports (authenticated)
    from app import static_views
    static_views.register_static_routes(app)

    # ---- Serve the built frontend (React/Vite) for all non-API routes
    # This enables React Router client-side navigation and serves the SPA.
    from flask import send_from_directory

    # Vite builds to backend/dist (sibling of backend/app); support legacy
    # backend/app/dist too.
    _dist_candidates = [BACKEND_DIR.parent / "dist", BACKEND_DIR / "dist"]
    _frontend_dist = next((c for c in _dist_candidates if (c / "index.html").is_file()), _dist_candidates[0])
    _frontend_index = _frontend_dist / "index.html"

    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def _serve_frontend(path):
        # Never intercept API routes — let the blueprints handle them.
        if path.startswith("api/"):
            return error_response(404, "Endpoint not found.", "NOT_FOUND")

        # Serve static assets (JS, CSS, images) from the dist folder.
        if path:
            static_path = _frontend_dist / path
            if static_path.is_file():
                return send_from_directory(str(_frontend_dist), path)

        # Everything else (React Router routes) serves index.html.
        if _frontend_index.is_file():
            return send_from_directory(str(_frontend_dist), "index.html")

        # Fallback if the frontend hasn't been built yet.
        return error_response(
            404,
            "Frontend not built. Run `npm run build` in the frontend folder.",
            "NOT_FOUND",
        )

    # ---- Create tables
    with app.app_context():
        db.create_all()
        run_migrations()
    if register_cli:
        _register_cli(app)

    return app


def _setup_cors(app):
    """Simple CORS for the frontend (with limited allowlist, never mirror)."""
    allowed = Config.allowed_frontend_origins()

    @app.after_request
    def _after(resp):
        origin = resp.request.environ.get("HTTP_ORIGIN") if hasattr(resp, "request") else None
        origin = origin or _request_origin(resp)
        if origin in allowed:
            resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-CSRF-Token"
        resp.headers["Access-Control-Allow-Credentials"] = "true"
        return resp

    from flask import request as _req

    def _request_origin(resp):
        try:
            return _req.environ.get("HTTP_ORIGIN", "")
        except Exception:  # noqa: BLE001
            return ""

    @app.route("/api/health", methods=["OPTIONS"])
    def _cors_options():
        return ""


def _register_cli(app):
    from app.scripts.seed_data import seed

    @app.cli.command("seed-data")
    def seed_cmd():
        seed(app)

    @app.cli.command("train-model")
    def train_cmd():
        from app.scripts.train_model import main as train_main
        train_main()
