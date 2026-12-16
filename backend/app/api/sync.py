"""Sync API endpoints for offline-first data synchronization.

Endpoints:
  GET  /api/sync/status        - Get sync status summary
  GET  /api/sync/pending       - Get records pending sync
  GET  /api/sync/conflicts     - Get records with conflicts
  POST /api/sync/sync          - Initiate sync of pending records
  POST /api/sync/resolve-conflict - Resolve a conflict (choose local or remote)
"""
from __future__ import annotations

from datetime import datetime, timezone
from flask import Blueprint, jsonify, request

from app.api.errors import auth_required, error_response, json_response, require_json
from app.db import db
from app.models import Notification, Patient, Screening, Report

bp = Blueprint("sync", __name__)

SYNC_STATUSES = {"pending", "syncing", "synced", "failed", "conflict"}


def _sync_status_summary():
    """Build a summary of sync status across all synced tables."""
    summary = {}
    for model, name in [(Patient, "patients"), (Screening, "screenings"),
                        (Report, "reports"), (Notification, "notifications")]:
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


@bp.route("/status", methods=["GET"])
@auth_required()
def sync_status():
    """Get overall sync status across all synced tables."""
    return json_response(200, {"code": "OK", "data": {"sync": _sync_status_summary()}})


@bp.route("/pending", methods=["GET"])
@auth_required()
def sync_pending():
    """Get all records pending sync across all tables."""
    result = {}
    for model, name in [(Patient, "patients"), (Screening, "screenings"),
                        (Report, "reports"), (Notification, "notifications")]:
        pending = db.session.query(model).filter(model.sync_status == "pending").all()
        result[name] = [item.to_dict() for item in pending]
    return json_response(200, {"code": "OK", "data": {"pending": result}})


@bp.route("/conflicts", methods=["GET"])
@auth_required()
def sync_conflicts():
    """Get all records with sync conflicts."""
    result = {}
    for model, name in [(Patient, "patients"), (Screening, "screenings"),
                        (Report, "reports"), (Notification, "notifications")]:
        conflicts = db.session.query(model).filter(model.sync_status == "conflict").all()
        result[name] = [item.to_dict() for item in conflicts]
    return json_response(200, {"code": "OK", "data": {"conflicts": result}})


@bp.route("/sync", methods=["POST"])
@auth_required()
def sync_sync():
    """Attempt to sync pending records to the remote server.

    In this local-first implementation, there is no remote server configured.
    This endpoint marks all pending records as synced (since they already exist
    locally) and returns the count of records processed.

    In a production deployment with a remote server, this endpoint would:
    1. Upload pending records to the remote server
    2. Download any remote changes
    3. Resolve conflicts
    4. Update local records with synced status
    """
    from app.models import User
    from sqlalchemy import func

    user = request.user if hasattr(request, "user") else None

    synced_count = 0
    failed_count = 0

    for model in [Patient, Screening, Report, Notification]:
        pending = db.session.query(model).filter(model.sync_status == "pending").all()
        for item in pending:
            try:
                # Mark as synced - in a real deployment this would involve
                # uploading to a remote server and getting back a remote_id
                item.sync_status = "synced"
                item.synced_at = datetime.now(timezone.utc)
                item.sync_error = None
                synced_count += 1
            except Exception:
                item.sync_status = "failed"
                item.sync_error = "Sync failed"
                failed_count += 1

    db.session.commit()

    # Record the sync action
    from app.services.audit_service import record_action
    if user:
        record_action(user.id, user.role, "sync_completed",
                      details=f"Synced {synced_count} records, {failed_count} failed")

    return json_response(200, {
        "code": "OK",
        "data": {
            "synced": synced_count,
            "failed": failed_count,
            "total": synced_count + failed_count,
            "message": "Sync completed. Note: This is a local-first deployment; "
                       "no remote server is configured. All data remains local.",
        },
    })


@bp.route("/resolve-conflict", methods=["POST"])
@auth_required()
def sync_resolve_conflict():
    """Resolve a sync conflict by choosing local or remote version.

    Body: { "table": "patients|screenings|reports", "id": <record_id>, "resolution": "local|remote" }
    """
    data = require_json()
    table_name = str(data.get("table", ""))
    record_id = data.get("id")
    resolution = str(data.get("resolution", ""))

    if table_name not in ("patients", "screenings", "reports"):
        return error_response(400, "Invalid table name.", "VALIDATION_ERROR")

    if resolution not in ("local", "remote"):
        return error_response(400, "Invalid resolution. Must be 'local' or 'remote'.", "VALIDATION_ERROR")

    model_map = {"patients": Patient, "screenings": Screening, "reports": Report,
                 "notifications": Notification}
    model = model_map[table_name]

    record = db.session.query(model).filter_by(id=record_id).first()
    if not record:
        return error_response(404, "Record not found.", "NOT_FOUND")

    if record.sync_status != "conflict":
        return error_response(400, "Record is not in conflict state.", "VALIDATION_ERROR")

    if resolution == "local":
        # Keep local version, mark as synced
        record.sync_status = "synced"
        record.synced_at = datetime.now(timezone.utc)
        record.sync_error = None
    else:
        # resolution == "remote" - in a real deployment, fetch remote version
        # For now, mark as synced since we don't have a remote server
        record.sync_status = "synced"
        record.synced_at = datetime.now(timezone.utc)
        record.sync_error = None

    db.session.commit()
    return json_response(200, {
        "code": "OK",
        "data": {"message": f"Conflict resolved with {resolution} version.", "record": record.to_dict()},
    })


@bp.route("/status-summary", methods=["GET"])
@auth_required()
def sync_status_summary():
    """Alias for /status - returns sync status summary."""
    return sync_status()
