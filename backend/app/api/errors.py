"""Shared Flask API utilities: error handlers, response helpers, auth."""
from functools import wraps

import jwt
from flask import current_app, jsonify, request

from app.models import User


def json_response(status, payload):
    return jsonify(payload), status


def error_response(status, message, code="ERROR", details=None):
    return json_response(status, {"code": code, "message": message, "details": details or {}})


def register_error_handlers(app):
    from werkzeug.exceptions import BadRequest, HTTPException, Unauthorized

    @app.errorhandler(404)
    def not_found(e):
        return error_response(404, "Endpoint not found", "NOT_FOUND")

    @app.errorhandler(405)
    def method_not_allowed(e):
        return error_response(405, "Method not allowed", "METHOD_NOT_ALLOWED")

    @app.errorhandler(400)
    def bad_request(e):
        msg = e.description if isinstance(e, BadRequest) else "Bad request"
        return error_response(400, str(msg), "BAD_REQUEST")

    @app.errorhandler(401)
    def unauthorized(e):
        return error_response(401, "Authentication required. Please log in.", "UNAUTHORIZED")

    @app.errorhandler(403)
    def forbidden(e):
        return error_response(403, "Access denied", "FORBIDDEN")

    @app.errorhandler(413)
    def too_large(e):
        return error_response(413, "File too large", "FILE_TOO_LARGE")

    @app.errorhandler(Exception)
    def unhandled(e):
        # Log server-side; never leak the stack to the client
        current_app.logger.exception("Unhandled error in %s", request.path)
        return error_response(500, "An unexpected error occurred", "INTERNAL_ERROR",
                              {"path": request.path})

    @app.errorhandler(HTTPException)
    def http_exc(e):
        return error_response(e.code or 500, e.description or "Error", "HTTP_ERROR")


def require_json():
    """Ensure the request body is valid JSON."""
    if not request.is_json:
        raise ValueError("Content-Type must be application/json")
    data = request.get_json(silent=True)
    if data is None and not request.data:
        raise ValueError("Request body is empty or malformed JSON")
    return data or {}


def auth_required(roles=None):
    """Decorator requiring a valid Authorization: Bearer <token>.

    Usage: @auth_required() or @auth_required(["admin", "doctor"]).
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = get_current_user()
            if user is None:
                return error_response(401, "Authentication required. Please log in.", "UNAUTHORIZED")
            if roles and user.role not in roles:
                return error_response(403, "This action requires a different role.", "FORBIDDEN")
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(fn):
    return auth_required(["admin"])(fn)


def doctor_required(fn):
    return auth_required(["doctor"])(fn)


def get_current_user():
    """Decode the Authorization Bearer token and return the active User or None."""
    token = request.headers.get("Authorization", "")
    if not token:
        return None
    if token.startswith("Bearer "):
        token = token[7:]
    if not token:
        return None
    try:
        payload = jwt.decode(
            token, current_app.config["SECRET_KEY"],
            algorithms=["HS256"],
            options={"verify_exp": True, "require": ["exp", "sub"]},
        )
    except Exception:  # noqa: BLE001
        return None
    user_id = payload.get("sub")
    if not user_id or not str(user_id).isdigit():
        return None
    user = User.query.get(int(user_id))
    if user and user.is_active:
        return user
    return None


def create_access_token(user: User, expires_hours=None):
    import datetime as _dt
    from app.config import Config
    hours = expires_hours or Config.TOKEN_EXPIRY_HOURS
    now = _dt.datetime.now(tz=_dt.timezone.utc)
    payload = {
        "sub": str(user.id),
        "exp": now + _dt.timedelta(hours=hours),
        "iat": now,
        "role": user.role,
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def validate_input(data, required_fields, types=None):
    """Validate required fields. Returns (ok, errors)."""
    errors = []
    for field in required_fields:
        if field not in data or data[field] is None or (
            isinstance(data[field], str) and not str(data[field]).strip()
        ):
            errors.append(f"'{field}' is required.")
    if types:
        for field, expected in types.items():
            if field in data and data[field] is not None and not isinstance(data[field], expected):
                errors.append(f"'{field}' has an invalid type.")
    return (not errors), errors


def paginate(query, page=1, per_page=20):
    page = max(1, int(page or 1))
    per_page = min(100, max(1, int(per_page or 20)))
    paged = query.paginate(page=page, per_page=per_page, error_out=False)
    return {
        "items": [i.to_dict() for i in paged.items],
        "page": page,
        "perPage": per_page,
        "total": paged.total,
        "pages": paged.pages or 1,
    }
