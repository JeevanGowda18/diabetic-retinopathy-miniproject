"""Lightweight public health endpoint for containers/probes."""
from flask import Blueprint, jsonify

from app.config import Config
from app.db import db
from pathlib import Path
from sqlalchemy import text

bp = Blueprint("health", __name__)


@bp.route("", methods=["GET"])
def health():
    """Health check that verifies backend process is alive.

    This endpoint returns 200 as long as the Flask process is running,
    regardless of database or AI model status. Use /api/ready for
    dependency-specific readiness checks.
    """
    return jsonify({
        "status": "ok",
        "app": "DR VISION AI",
    }), 200


@bp.route("/ready", methods=["GET"])
def ready():
    """Readiness check that verifies database connectivity and AI model.

    Returns 200 only when the database is connected and the AI model
    configuration is valid. Reports individual component status so the
    frontend can show granular availability.
    """
    db_ok = False
    db_error = None
    model_ok = False
    model_error = None

    # Check database connectivity
    try:
        db.session.execute(text("SELECT 1"))
        db.session.commit()
        db_ok = True
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        db_error = str(exc)

    # Check AI model configuration
    try:
        model_path = Path(Config.MODEL_PATH)
        model_arch = Config.MODEL_ARCH
        model_input_size = Config.MODEL_INPUT_SIZE

        # Verify model file/directory exists
        model_exists = model_path.exists()

        if model_arch and model_arch.strip() and model_exists:
            # Model is configured and exists - mark as OK
            model_ok = True
            model_error = None
        else:
            # Model not configured
            model_ok = False
            model_error = f"No AI model configured. MODEL_ARCH={model_arch}, path_exists={model_exists}"

    except Exception as exc:  # noqa: BLE001
        model_ok = False
        model_error = str(exc)

    all_ready = db_ok and model_ok
    http_status = 200 if all_ready else 503

    return jsonify({
        "status": "ready" if all_ready else "not_ready",
        "database": "connected" if db_ok else "disconnected",
        "database_error": db_error,
        "ai_model": "available" if model_ok else "unavailable",
        "ai_model_error": model_error,
        "model_arch": model_arch,
        "model_input_size": model_input_size,
    }), http_status