"""Notifications API — the screening-event notification bell.

Access control:
  * every route requires an authenticated account,
  * a user only ever sees notifications addressed to them or to their role,
  * a doctor can never read another doctor's screening notifications.
"""
from flask import Blueprint, request

from app.api.errors import auth_required, error_response, json_response
from app.db import db
from app.models import Notification
from app.services.notification_service import (
    mark_all_read, mark_read, read_notification_ids, visible_notifications,
)

bp = Blueprint("notifications", __name__)


def _payload(user, limit: int = 50):
    visible = visible_notifications(user)
    read_ids = read_notification_ids(user, [n.id for n in visible]) if visible else set()
    items = [n.to_dict(is_read=n.id in read_ids) for n in visible[:limit]]
    return {
        "items": items,
        "total": len(visible),
        "unreadCount": sum(1 for n in visible if n.id not in read_ids),
    }


@bp.route("/", methods=["GET"])
@bp.route("", methods=["GET"])
@auth_required()
def list_notifications():
    from app.api.errors import get_current_user
    user = get_current_user()
    try:
        limit = int(request.args.get("limit", 50))
    except (TypeError, ValueError):
        limit = 50
    limit = max(1, min(limit, 200))

    data = _payload(user, limit)
    if str(request.args.get("unreadOnly", "")).lower() in ("1", "true", "yes"):
        data["items"] = [i for i in data["items"] if not i["isRead"]]
    return json_response(200, {"code": "OK", "data": data})


@bp.route("/unread-count", methods=["GET"])
@auth_required()
def unread_count():
    from app.api.errors import get_current_user
    user = get_current_user()
    visible = visible_notifications(user)
    read_ids = read_notification_ids(user, [n.id for n in visible]) if visible else set()
    count = sum(1 for n in visible if n.id not in read_ids)
    return json_response(200, {"code": "OK", "data": {"unreadCount": count}})


@bp.route("/<int:notification_id>/read", methods=["POST"])
@auth_required()
def read_one(notification_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    notification = Notification.query.get(notification_id)
    if notification is None:
        return error_response(404, "Notification not found.", "NOT_FOUND")

    # A notification may only be read by somebody it is addressed to.
    visible_ids = {n.id for n in visible_notifications(user)}
    if notification.id not in visible_ids:
        return error_response(403, "This notification is not addressed to you.", "FORBIDDEN")

    changed = mark_read(user, notification)
    if changed:
        db.session.commit()
    return json_response(200, {"code": "OK", "message": "Notification marked as read.",
                               "data": notification.to_dict(is_read=True)})


@bp.route("/read-all", methods=["POST"])
@auth_required()
def read_all():
    from app.api.errors import get_current_user
    user = get_current_user()
    count = mark_all_read(user)
    if count:
        db.session.commit()
    return json_response(200, {"code": "OK", "message": f"{count} notification(s) marked as read.",
                               "data": {"marked": count}})
