"""Authentication API: login, logout, current user, change password, admin bootstrap."""
import datetime
import time

from flask import Blueprint, jsonify, request

from app.api.errors import (
    auth_required, create_access_token, error_response, json_response, require_json,
)
from app.db import db
from app.models import RoleEnum, User
from app.services.audit_service import record_action
from app.utils.security import (
    generate_token, hash_password, validate_password, validate_email,
    normalize_email, sanitize_string, verify_password, PHONE_RE, validate_name,
)
from app.config import Config

bp = Blueprint("auth", __name__)

# Simple in-memory login rate limiter (per IP)
_LOGIN_ATTEMPTS = {}
_LOGIN_LIMIT = Config.RATE_LIMIT_LOGIN
_LOGIN_WINDOW = 300  # seconds


def _check_rate_limit(ip):
    now = time.time()
    attempts = [t for t in _LOGIN_ATTEMPTS.get(ip, []) if now - t < _LOGIN_WINDOW]
    _LOGIN_ATTEMPTS[ip] = attempts
    if len(attempts) >= _LOGIN_LIMIT:
        return True
    _LOGIN_ATTEMPTS[ip] = attempts + [now]
    return False


def _login_response(user):
    token = create_access_token(user)
    user.last_login_at = datetime.datetime.now(datetime.timezone.utc)
    db.session.commit()
    return {
        "user": user.to_dict(with_email=True),
        "token": token,
        "tokenType": "Bearer",
        "expiresInHours": Config.TOKEN_EXPIRY_HOURS,
    }


@bp.route("/login", methods=["POST"])
def login():
    data = require_json()
    errors = []
    email = sanitize_string(str(data.get("email", "")))
    password = data.get("password") or ""

    if not email:
        errors.append("Email is required.")
    elif not validate_email(email):
        errors.append("Please enter a valid email address.")
    if not password:
        errors.append("Password is required.")

    # Rate limiting even on invalid attempts
    ip = request.environ.get("REMOTE_ADDR", "unknown")
    if _check_rate_limit(ip):
        return error_response(429, "Too many login attempts. Please wait a few minutes and try again.",
                              "RATE_LIMITED")

    if errors:
        return error_response(400, "Invalid credentials.", "VALIDATION_ERROR", {"errors": errors})

    user = User.query.filter(User.email == normalize_email(email)).first()
    if user and user.is_active and verify_password(password, user.password_hash):
        record_action(user.id, user.role, "login", details="Successful login")
        return json_response(200, {"code": "OK", "data": _login_response(user)})

    found = User.query.filter_by(email=normalize_email(email)).first()
    record_action(found.id if found else 0, (found.role if found else "unknown"),
                  "login_failed", target_id=email, details="Invalid credentials attempt")
    return error_response(401, "Invalid email or password.", "AUTH_FAILED")


@bp.route("/logout", methods=["POST"])
@auth_required()
def logout():
    return error_response(200, "You have been logged out.", "OK")


@bp.route("/me", methods=["GET"])
@auth_required()
def me():
    user = request.user if hasattr(request, "user") else None
    from app.api.errors import get_current_user
    user = get_current_user()
    if not user:
        return error_response(401, "Authentication required.", "UNAUTHORIZED")
    return json_response(200, {"code": "OK", "data": user.to_dict(with_email=True)})


@bp.route("/change-password", methods=["POST"])
@auth_required()
def change_password():
    user = None
    from app.api.errors import get_current_user
    user = get_current_user()
    if not user:
        return error_response(401, "Authentication required.", "UNAUTHORIZED")
    data = require_json()
    ok, errors = validate_password(data.get("newPassword", ""))
    current = data.get("currentPassword", "")
    if not current or not verify_password(current, user.password_hash):
        errors.append("Current password is incorrect.")
    if data.get("newPassword") != data.get("confirmPassword"):
        errors.append("Passwords do not match.")
    if not ok:
        return error_response(400, "Password requirements not met.", "VALIDATION_ERROR", {"errors": errors})
    user.password_hash = hash_password(data["newPassword"])
    db.session.commit()
    record_action(user.id, user.role, "password_changed", details="Password updated by user")
    return json_response(200, {"code": "OK", "message": "Password changed successfully."})


@bp.route("/bootstrap-admin", methods=["POST"])
def bootstrap_admin():
    """First-run helper: create the initial administrator account."""
    data = require_json()
    email = normalize_email(str(data.get("email", "")))
    password = data.get("password", "")
    name = sanitize_string(str(data.get("name", "Administrator")))
    ok, errors = validate_password(password)
    if not validate_email(email):
        errors.append("Please enter a valid admin email.")
    if ok and User.query.filter_by(email=email).first():
        errors.append("Admin account already exists.")
    if errors:
        return error_response(400, "Could not create admin.", "VALIDATION_ERROR", {"errors": errors})
    user = User(
        name=name,
        email=email,
        role=RoleEnum.ADMIN.value,
        password_hash=hash_password(password),
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return json_response(200, {"code": "OK", "message": "Administrator account created.", "user": user.to_dict(with_email=True)})


@bp.route("/signup", methods=["POST"])
def signup():
    """Public user registration endpoint."""
    data = require_json()
    errors = []

    name = sanitize_string(str(data.get("name", "")))
    email = normalize_email(str(data.get("email", "")))
    password = data.get("password") or ""
    confirm_password = data.get("confirmPassword") or ""
    role = sanitize_string(str(data.get("role", RoleEnum.STAFF.value)))
    phone = sanitize_string(str(data.get("phone", "")))

    # Validate required fields
    if not name:
        errors.append("Full name is required.")
    elif not validate_name(name):
        errors.append("Full name contains invalid characters.")
    if not email:
        errors.append("Email address is required.")
    elif not validate_email(email):
        errors.append("Please enter a valid email address.")
    if not password:
        errors.append("Password is required.")
    if not confirm_password:
        errors.append("Please confirm your password.")
    if password and confirm_password and password != confirm_password:
        errors.append("Passwords do not match.")
    if phone and not PHONE_RE.match(phone):
        errors.append("Please enter a valid phone number.")

    # Validate role
    try:
        RoleEnum(role)
    except ValueError:
        errors.append("Invalid role selected.")
        role = RoleEnum.STAFF.value

    # Check duplicate email
    if email and User.query.filter_by(email=email).first():
        errors.append("An account with this email address already exists.")

    # Validate password strength
    if password:
        ok, pw_errors = validate_password(password)
        if not ok:
            errors.extend(pw_errors)

    if errors:
        return error_response(400, "Registration failed.", "VALIDATION_ERROR", {"errors": errors})

    try:
        user = User(
            name=name,
            email=email,
            phone=phone or None,
            role=role,
            password_hash=hash_password(password),
            is_active=True,
        )
        db.session.add(user)
        db.session.commit()
        record_action(user.id, user.role, "signup", details="New user registered via public signup")
        return json_response(201, {
            "code": "OK",
            "message": "Account created successfully. You can now sign in.",
            "user": user.to_dict(with_email=True),
        })
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        return error_response(500, "Could not create account. Please try again later.", "SERVER_ERROR")
