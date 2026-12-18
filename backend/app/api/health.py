"""Lightweight public health endpoint for containers/probes."""
import socket
import time
from flask import Blueprint, jsonify

from app.config import Config
from app.db import db
from pathlib import Path
from sqlalchemy import text

bp = Blueprint("health", __name__)

# Cache for the internet probe so periodic UI polling never hammers DNS or
# burns timeouts: {epoch_seconds: bool}
_INTERNET_PROBE_CACHE: dict = {"at": 0.0, "internet": None}
_PROBE_TTL_SECONDS = 15
_PROBE_TIMEOUT_SECONDS = 2.0
# Well-known public IPs used as connectivity probes (port 443 / 53). Probing
# by IP avoids depending on DNS, which also fails when offline.
_PROBE_TARGETS = (("1.1.1.1", 443), ("8.8.8.8", 53))


def probe_internet(timeout: float = _PROBE_TIMEOUT_SECONDS) -> bool:
    """Return True when this machine can reach the public internet.

    Used only for feature availability (email / remote sync) — never for
    core screening, which works fully offline. Results are cached for a
    short TTL.
    """
    now = time.time()
    cached = _INTERNET_PROBE_CACHE["internet"]
    if cached is not None and now - _INTERNET_PROBE_CACHE["at"] < _PROBE_TTL_SECONDS:
        return cached

    reachable = False
    for host, port in _PROBE_TARGETS:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                reachable = True
                break
        except OSError:
            continue

    _INTERNET_PROBE_CACHE["at"] = now
    _INTERNET_PROBE_CACHE["internet"] = reachable
    return reachable


@bp.route("/connectivity", methods=["GET"])
def connectivity():
    """Report internet availability separately from backend availability.

    The backend answering this endpoint proves the local server is up; the
    ``internet`` field reports whether outbound connectivity exists (for
    email / remote synchronization). Offline screening never depends on it.
    """
    from datetime import datetime, timezone
    internet = probe_internet()
    return jsonify({
        "backend": "reachable",
        "internet": internet,
        "internetMessage": (
            "Internet connection available."
            if internet else
            "No internet connection. Local screening, reports and records "
            "continue to work; email delivery and remote sync are unavailable."
        ),
        "remoteSyncConfigured": bool(Config.SYNC_REMOTE_URL),
        "checkedAt": datetime.now(timezone.utc).isoformat(),
    }), 200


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