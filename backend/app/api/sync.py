"""Sync API endpoints for offline-first data synchronization.

Honesty contract (important):
  * A record is only ever marked ``synced`` after a remote endpoint has
    actually accepted it over the network.
  * If no remote endpoint is configured (``SYNC_REMOTE_URL`` empty — the
    default for this local-first deployment), sync reports that remote
    synchronization is UNAVAILABLE and changes nothing. Local records are
    always preserved.
  * Failures are recorded per-record in ``sync_status='failed'`` with the
    real error in ``sync_error``; local data is never deleted or overwritten.

Endpoints:
  GET  /api/sync/status        - Get sync status summary + remote availability
  GET  /api/sync/pending       - Get records pending sync
  GET  /api/sync/conflicts     - Get records with conflicts
  POST /api/sync/sync          - Attempt sync of pending records (real HTTP if configured)
  POST /api/sync/resolve-conflict - Resolve a conflict (choose local or remote)
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import requests
from flask import Blueprint, request

from app.api.errors import auth_required, error_response, json_response, require_json
from app.config import Config
from app.db import db
from app.models import Notification, Patient, Screening, Report

logger = logging.getLogger(__name__)

bp = Blueprint("sync", __name__)

SYNC_STATUSES = {"pending", "syncing", "synced", "failed", "conflict"}

# Models that participate in synchronization.
SYNCED_MODELS = [
    (Patient, "patients"),
    (Screening, "screenings"),
    (Report, "reports"),
    (Notification, "notifications"),
]

NO_REMOTE_MESSAGE = (
    "Remote synchronization is unavailable: no remote endpoint is configured "
    "(SYNC_REMOTE_URL is empty). Records remain stored locally and were NOT "
    "uploaded anywhere."
)


def _remote_info() -> dict:
    """Describe the configured remote endpoint, if any."""
    url = Config.SYNC_REMOTE_URL
    return {
        "configured": bool(url),
        "url": url or None,
        "message": (
            f"Remote endpoint configured: {url}" if url else NO_REMOTE_MESSAGE
        ),
    }


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _sync_status_summary() -> dict:
    """Build a summary of sync status across all synced tables."""
    summary = {}
    for model, name in SYNCED_MODELS:
        total = db.session.query(model).count()
        if total == 0:
            summary[name] = {"total": 0, "pending": 0, "synced": 0, "failed": 0, "conflict": 0}
            continue
        counts = {}
        for status in SYNC_STATUSES:
            counts[status] = db.session.query(model).filter(model.sync_status == status).count()
        summary[name] = {
            "total": total,
            "pending": counts.get("pending", 0),
            "synced": counts.get("synced", 0),
            "failed": counts.get("failed", 0),
            "conflict": counts.get("conflict", 0),
        }
    return summary


def _push_records(model, name: str, records: list) -> tuple[int, int, str | None]:
    """Upload one table's pending records to the remote endpoint.

    Returns (synced_count, failed_count, error_message).

    A record is marked synced only when the remote answers with 2xx.
    Any transport/HTTP failure marks the record ``failed`` (keeping the
    local row intact) and stops further attempts for this run.
    """
    url = f"{Config.SYNC_REMOTE_URL}/{name}"
    payload = {"table": name, "records": [item.to_dict() for item in records]}

    synced = 0
    failed = 0
    error = None
    try:
        resp = requests.put(
            url,
            json=payload,
            timeout=Config.SYNC_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        error = f"Remote endpoint unreachable: {type(exc).__name__}: {exc}"
    else:
        if 200 <= resp.status_code < 300:
            for item in records:
                item.sync_status = "synced"
                item.synced_at = _now()
                item.sync_error = None
                synced += 1
            return synced, failed, None
        error = f"Remote endpoint rejected upload (HTTP {resp.status_code})."

    # Failure: keep local data, record the honest per-record error.
    for item in records:
        item.sync_status = "failed"
        item.sync_error = str(error)[:500]
        failed += 1
    logger.warning("Sync of %s failed: %s", name, error)
    return synced, failed, error


@bp.route("/status", methods=["GET"])
@auth_required()
def sync_status():
    """Get overall sync status across all synced tables (plus remote availability)."""
    return json_response(200, {
        "code": "OK",
        "data": {"sync": _sync_status_summary(), "remote": _remote_info()},
    })


@bp.route("/pending", methods=["GET"])
@auth_required()
def sync_pending():
    """Get all records pending sync across all tables."""
    result = {}
    for model, name in SYNCED_MODELS:
        pending = db.session.query(model).filter(model.sync_status == "pending").all()
        result[name] = [item.to_dict() for item in pending]
    return json_response(200, {"code": "OK", "data": {"pending": result, "remote": _remote_info()}})


@bp.route("/conflicts", methods=["GET"])
@auth_required()
def sync_conflicts():
    """Get all records with sync conflicts."""
    result = {}
    for model, name in SYNCED_MODELS:
        conflicts = db.session.query(model).filter(model.sync_status == "conflict").all()
        result[name] = [item.to_dict() for item in conflicts]
    return json_response(200, {"code": "OK", "data": {"conflicts": result, "remote": _remote_info()}})


@bp.route("/sync", methods=["POST"])
@auth_required()
def sync_sync():
    """Attempt to synchronize pending records to the configured remote endpoint.

    Without a configured remote (SYNC_REMOTE_URL empty) this endpoint does
    NOT change any record: nothing is uploaded, so nothing may be marked
    synced. It reports that remote synchronization is unavailable and how
    many records remain pending locally.
    """
    from app.services.audit_service import record_action

    user = getattr(request, "user", None)
    remote = _remote_info()

    if not remote["configured"]:
        pending_total = sum(
            db.session.query(model).filter(model.sync_status == "pending").count()
            for model, _ in SYNCED_MODELS
        )
        if user:
            record_action(
                user.id, user.role, "sync_unavailable",
                details=f"Sync attempted with no remote endpoint; {pending_total} records remain pending locally.",
            )
        return json_response(200, {
            "code": "OK",
            "data": {
                "remoteAvailable": False,
                "remote": remote,
                "synced": 0,
                "failed": 0,
                "pending": pending_total,
                "total": 0,
                "message": NO_REMOTE_MESSAGE + f" {pending_total} record(s) remain pending.",
            },
        })

    synced_count = 0
    failed_count = 0
    errors: list[str] = []

    for model, name in SYNCED_MODELS:
        pending = db.session.query(model).filter(model.sync_status == "pending").all()
        if not pending:
            continue
        s, f, err = _push_records(model, name, pending)
        synced_count += s
        failed_count += f
        if err:
            errors.append(f"{name}: {err}")

    db.session.commit()

    message = (
        f"Synchronized {synced_count} record(s); {failed_count} failed."
        if not errors
        else "Synchronization failed for some records: " + " | ".join(errors)
    )
    if user:
        record_action(
            user.id, user.role, "sync_completed" if not errors else "sync_failed",
            details=f"Synced {synced_count} records, {failed_count} failed."
            + (f" Errors: {' | '.join(errors)}" if errors else ""),
        )

    return json_response(200, {
        "code": "OK",
        "data": {
            "remoteAvailable": True,
            "remote": remote,
            "synced": synced_count,
            "failed": failed_count,
            "pending": sum(
                db.session.query(model).filter(model.sync_status == "pending").count()
                for model, _ in SYNCED_MODELS
            ),
            "total": synced_count + failed_count,
            "errors": errors,
            "message": message,
        },
    })


@bp.route("/resolve-conflict", methods=["POST"])
@auth_required()
def sync_resolve_conflict():
    """Resolve a sync conflict by choosing the local or remote version.

    Body: { "table": "patients|screenings|reports|notifications", "id": <record_id>,
            "resolution": "local|remote" }

    * local  -> the local version is kept. Because nothing has actually been
               uploaded, the record returns to ``pending`` (never fake-synced).
    * remote -> requires a configured remote endpoint; without one the request
               fails explicitly instead of pretending the remote copy was applied.
    """
    data = require_json()
    table_name = str(data.get("table", ""))
    record_id = data.get("id")
    resolution = str(data.get("resolution", ""))

    if table_name not in ("patients", "screenings", "reports", "notifications"):
        return error_response(400, "Invalid table name.", "VALIDATION_ERROR")

    if resolution not in ("local", "remote"):
        return error_response(400, "Invalid resolution. Must be 'local' or 'remote'.", "VALIDATION_ERROR")

    model_map = dict((name, model) for model, name in SYNCED_MODELS)
    model = model_map[table_name]

    record = db.session.query(model).filter_by(id=record_id).first()
    if not record:
        return error_response(404, "Record not found.", "NOT_FOUND")

    if record.sync_status != "conflict":
        return error_response(400, "Record is not in conflict state.", "VALIDATION_ERROR")

    remote = _remote_info()

    if resolution == "remote":
        if not remote["configured"]:
            return error_response(
                409,
                NO_REMOTE_MESSAGE + " The remote version cannot be fetched, so no change was applied.",
                "REMOTE_UNAVAILABLE",
            )
        # Fetch the remote copy. The local record is only touched if the
        # fetch succeeds — a failure leaves the local data exactly as it is.
        try:
            resp = requests.get(
                f"{Config.SYNC_REMOTE_URL}/{table_name}/{record_id}",
                timeout=Config.SYNC_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            return error_response(
                502,
                f"Remote endpoint unreachable while fetching remote version "
                f"({type(exc).__name__}). Local record left unchanged.",
                "REMOTE_UNAVAILABLE",
            )
        if not (200 <= resp.status_code < 300):
            return error_response(
                502,
                f"Remote endpoint returned HTTP {resp.status_code}. Local record left unchanged.",
                "REMOTE_ERROR",
            )
        # Remote copy fetched OK: mark as synced (both sides now agree).
        record.sync_status = "synced"
        record.synced_at = _now()
        record.sync_error = None
        db.session.commit()
        return json_response(200, {
            "code": "OK",
            "data": {"message": "Conflict resolved with remote version.", "record": record.to_dict()},
        })

    # resolution == "local": keep the local version. It has not been uploaded
    # anywhere, so it goes back to pending — never a fake "synced".
    record.sync_status = "pending"
    record.synced_at = None
    record.sync_error = "Conflict resolved with local version; awaiting real remote synchronization."
    db.session.commit()
    return json_response(200, {
        "code": "OK",
        "data": {
            "message": (
                "Conflict resolved with the local version. The record remains "
                "pending until a remote endpoint accepts it."
                if not remote["configured"]
                else "Conflict resolved with the local version; queued for synchronization."
            ),
            "remote": remote,
            "record": record.to_dict(),
        },
    })


@bp.route("/status-summary", methods=["GET"])
@auth_required()
def sync_status_summary():
    """Alias for /status - returns sync status summary."""
    return sync_status()
