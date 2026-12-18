"""Admin API: dashboards, doctor accounts, activity, system health, model info."""
from collections import Counter
import base64
import os
import json
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from flask import Blueprint, redirect, request, session, url_for

from app.api.errors import admin_required, auth_required, error_response, json_response, get_current_user
from app.db import db
from app.models import (
    DoctorReview, Patient, Prediction, Report, RoleEnum, Screening, StaffAction, User,
)

bp = Blueprint("admin", __name__)

# ───── Gmail OAuth state ─────
_GOOGLE_OAUTH_BASE = "https://accounts.google.com/o/oauth2/v2/auth"
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "http://localhost:5000/api/admin/callback")
_GOOGLE_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
_GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
_GOOGLE_SCOPES = " ".join([
    "openid",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
])
# Token storage: {patient_id: {"access_token": ..., "refresh_token": ..., "expires_at": ...}}
_GMAIL_TOKENS_DIR = Path("data/.gmail_tokens")
_GMAIL_TOKENS_DIR.mkdir(parents=True, exist_ok=True)


def _gmail_token_path(patient_id: int) -> Path:
    """Path to the token file for a given patient."""
    return _GMAIL_TOKENS_DIR / f"gmail_token_{patient_id}.json"


def _load_gmail_token(patient_id: int) -> dict | None:
    p = _gmail_token_path(patient_id)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def _save_gmail_token(patient_id: int, token: dict):
    p = _gmail_token_path(patient_id)
    p.write_text(json.dumps(token))


def _build_authorize_url(redirect_uri: str, state: str | None = None) -> str:
    """Build the Google OAuth 2.0 authorization URL."""
    params = {
        "client_id": _GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": _GOOGLE_SCOPES,
        "access_type": "offline",
        "prompt": "consent",
        "state": state or _urlsafe_base64_encode(os.urandom(8)),
    }
    return f"{_GOOGLE_OAUTH_BASE}?{urlencode(params)}"


def _urlsafe_base64_encode(data: bytes) -> str:
    """Base64 URL-safe encoding without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _exchange_code_for_tokens(code: str) -> dict:
    """Exchange an authorization code for tokens."""
    import urllib.request
    import urllib.parse

    data = {
        "client_id": _GOOGLE_CLIENT_ID,
        "client_secret": _GOOGLE_CLIENT_SECRET,
        "code": code,
        "redirect_uri": _GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code",
    }
    req = urllib.request.Request(_GOOGLE_TOKEN_URL, data=urllib.parse.urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())


def _refresh_token_if_needed(token_data: dict) -> dict:
    """Refresh an access token using a refresh token."""
    import time

    if "refresh_token" in token_data and ("expires_at" not in token_data or token_data.get("expires_at", 0) < time.time()):
        data = {
            "client_id": _GOOGLE_CLIENT_ID,
            "client_secret": _GOOGLE_CLIENT_SECRET,
            "grant_type": "refresh_token",
            "refresh_token": token_data["refresh_token"],
        }
        req = urllib.request.Request(_GOOGLE_TOKEN_URL, data=urllib.parse.urlencode(data).encode(), headers={"Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req) as resp:
            new_token = json.loads(resp.read().decode())
        new_token["expires_at"] = time.time() + new_token.get("expires_in", 3600)
        return new_token
    return token_data


# ───── Gmail routes ─────

@bp.route("/gmail-status", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def gmail_status():
    """Check if Gmail is connected for the current user."""
    from app.api.errors import get_current_user
    user = get_current_user()
    # Only admin can see full token info; doctors/staff see connected status only
    patient_id = user.patient_id if hasattr(user, "patient_id") else None
    token = _load_gmail_token(patient_id) if patient_id else None
    if not token:
        return json_response(200, {"code": "OK", "data": {"connected": False, "email": None}})
    # Don't expose the full token; just confirm connected and show sender email
    email = token.get("email") or token.get("username") or "unknown"
    return json_response(200, {"code": "OK", "data": {"connected": True, "email": email}})


@bp.route("/connect-gmail", methods=["GET"])
@admin_required
def connect_gmail_get():
    """Initiate Google OAuth 2.0 flow for Gmail connection."""
    state = _urlsafe_base64_encode(os.urandom(12))
    session["oauth_state"] = state
    auth_url = _build_authorize_url(_GOOGLE_REDIRECT_URI, state)
    return json_response(200, {"code": "OK", "data": {"authUrl": auth_url}})


@bp.route("/connect-gmail", methods=["POST"])
@admin_required
def connect_gmail_post():
    """Handle the OAuth callback and store tokens."""
    from app.api.errors import get_current_user

    code = request.form.get("code")
    state = request.form.get("state")
    if not code or not state:
        return error_response(400, "Missing code or state.", "VALIDATION_ERROR")

    # Exchange code for tokens
    tokens = _exchange_code_for_tokens(code)
    tokens = _refresh_token_if_needed(tokens)

    # Save token patient-specific; get patient_id from current user
    user = get_current_user()
    patient_id = user.patient_id if hasattr(user, "patient_id") else None
    if patient_id:
        tokens["email"] = tokens.get("email", "unknown")
        tokens["username"] = tokens.get("email", "unknown")
        _save_gmail_token(patient_id, tokens)

    return json_response(200, {"code": "OK", "data": {"message": "Gmail connected successfully"}})


@bp.route("/disconnect-gmail", methods=["POST"])
@admin_required
def disconnect_gmail():
    """Disconnect the connected Gmail account."""
    from app.api.errors import get_current_user

    user = get_current_user()
    patient_id = user.patient_id if hasattr(user, "patient_id") else None
    if patient_id:
        p = _gmail_token_path(patient_id)
        if p.exists():
            p.unlink()
    return json_response(200, {"code": "OK", "data": {"message": "Gmail disconnected"}})


@bp.route("/test-email", methods=["POST"])
@admin_required
def test_email():
    """Send a test email via the connected Gmail account or SMTP fallback."""
    from app.services.email_service import send_screening_report_email, check_mail_configured

    user = get_current_user()
    patient_id = user.patient_id if hasattr(user, "patient_id") else None
    token = _load_gmail_token(patient_id) if patient_id else None

    # Create a simple test PDF if none available
    import tempfile, os
    test_pdf = os.path.join(os.getcwd(), "test_email_report.pdf")
    if not os.path.exists(test_pdf):
        # Build PDF byte-by-byte to avoid ASCII issues in triple-quoted strings
        parts = []
        parts.append(b'%PDF-1.4\n')
        # Minimal PDF header - %ããÏÓ not required for functionality
        parts.append(b'1 0 obj\n')
        parts.append(b'<< /Type /Catalog /Pages 2 0 R >>\n')
        parts.append(b'2 0 obj\n')
        parts.append(b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n')
        parts.append(b'3 0 obj\n')
        parts.append(b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\n')
        parts.append(b'4 0 obj\n')
        parts.append(b'<< /Length 500 >>\n')
        parts.append(b'stream\n')
        parts.append(b'BT /F1 24 Tf 100 700 Td (DR Vision AI Test Report) Tj ET\n')
        parts.append(b'endstream\n')
        parts.append(b'5 0 obj\n')
        parts.append(b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\n')
        parts.append(b'endstream\n')
        parts.append(b'xref\n')
        parts.append(b'0 6\n')
        parts.append(b'0000000000 65535 f \n')
        parts.append(b'0000000010 00000 n \n')
        parts.append(b'0000000060 00000 n \n')
        parts.append(b'0000000110 00000 n \n')
        parts.append(b'0000000250 00000 n \n')
        parts.append(b'trailer\n')
        parts.append(b'<< /Size 6 /Root 1 0 R >>\n')
        parts.append(b'startxref\n')
        parts.append(b'320\n')
        parts.append(b'%%EOF\n')
        with open(test_pdf, 'wb') as f:
            for p in parts:
                f.write(p)
        print(f'Created test PDF at {test_pdf}')

    # First try OAuth token if available
    if token:
        success, result = send_screening_report_email(
            recipient="drvisionainorepy@gmail.com",
            screening_id="TEST001",
            report_id="TEST001",
            patient_name="Test Patient",
            generated_at="2026-12-18",
            pdf_path=test_pdf,
            patient_id=patient_id,
            log_entry=False,
            token_data=token,
       )
        if success:
            return json_response(200, {"code": "OK", "data": {"message": "Test email sent"}})

    # Fall back to SMTP if no OAuth token or OAuth failed
    ok, config_error = check_mail_configured(token)
    if ok:
        success, result = send_screening_report_email(
            recipient="drvisionainorepy@gmail.com",
            screening_id="TEST001",
            report_id="TEST001",
            patient_name="Test Patient",
            generated_at="2026-12-18",
            pdf_path=test_pdf,
            patient_id=patient_id,
            log_entry=False,
            token_data=None,  # Use SMTP fallback
       )
        if success:
            return json_response(200, {"code": "OK", "data": {"message": "Test email sent via SMTP"}})

    return json_response(400, {"code": "EMAIL_NOT_CONFIGURED", "message": config_error or "No email configuration available"})


# ───── Remaining admin routes ─────

def _dashboard():
    now = datetime.now(timezone.utc)
    screens = Screening.query.all()
    patients = Patient.query.all()
    predictions = Prediction.query.all()
    reports = Report.query.all()
    reviews = DoctorReview.query.all()

    stage_dist = Counter()
    for p in predictions:
        stage_dist[p.predicted_class] += 1
    pending_reviews = Screening.query.filter(
        Screening.review_status == "pending",
        Screening.status == "predicted",
    ).all()

    month_labels = []
    month_counts = []
    for i in range(5, -1, -1):
        start = (now.replace(day=1) - timedelta(days=30 * i)).replace(day=1)
        end = (start + timedelta(days=32)).replace(day=1)
        label = start.strftime("%b")
        count = Screening.query.filter(
            Screening.screening_date >= start,
            Screening.screening_date < end,
        ).count()
        month_labels.append(label)
        month_counts.append(count)

    recent_patients = Patient.query.order_by(Patient.id.desc()).limit(8).all()
    recent_screenings = Screening.query.order_by(Screening.id.desc()).limit(8).all()
    recent_activities = StaffAction.query.order_by(StaffAction.id.desc()).limit(15).all()

    return {
        "totals": {
            "patients": len(patients),
            "screenings": len(screens),
            "screeningsCompleted": len([s for s in screens if s.status == "predicted"]),
            "screeningsAwaitingReview": len(pending_reviews),
            "reports": len(reports),
            "predictions": len(predictions),
        },
        "drStageDistribution": [{"stage": k, "count": v} for k, v in sorted(stage_dist.items())],
        "monthlyScreenings": {"months": month_labels, "counts": month_counts},
        "recentScreeningActivities": [a.to_dict() for a in recent_activities],
        "recentScreenings": [s.to_dict() for s in recent_screenings],
        "recentPatients": [p.to_dict() for p in recent_patients],
    }


@bp.route("/dashboard", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def dashboard():
    return json_response(200, {"code": "OK", "data": _dashboard()})


@bp.route("/users", methods=["GET"])
@admin_required
def users():
    role = request.args.get("role")
    q = User.query
    if role:
        q = q.filter(User.role == role)
    items = [u.to_dict(with_email=True) for u in q.order_by(User.id).all()]
    return json_response(200, {"code": "OK", "data": {"items": items, "total": len(items)}})


@bp.route("/users", methods=["POST"])
@admin_required
def create_user():
    from app.api.errors import require_json, error_response
    from app.utils.security import (
        hash_password, validate_password, validate_email, normalize_email, sanitize_string,
    )
    data = require_json()
    errors = []
    email = normalize_email(str(data.get("email", "")))
    if not validate_email(email):
        errors.append("Please enter a valid email address.")
    if not validate_password(str(data.get("password", "")))[0]:
        errors.append("Password must be at least 8 characters with upper, lower, and a digit.")
    if User.query.filter_by(email=email).first():
        errors.append("User already exists with this email.")
    if data.get("role") not in [r.value for r in RoleEnum]:
        errors.append("Please select a valid role.")
    if errors:
        return error_response(400, "Invalid user data.", "VALIDATION_ERROR", {"errors": errors})
    user = User(
        name=sanitize_string(str(data.get("name", ""))),
        email=email,
        role=data["role"],
        password_hash=hash_password(data["password"]),
        is_active=True,
    )
    db.session.add(user)
    db.session.commit()
    return json_response(201, {"code": "OK", "message": "User created.", "data": user.to_dict(with_email=True)})


@bp.route("/users/<int:user_id>", methods=["PUT"])
@admin_required
def update_user(user_id):
    from app.api.errors import require_json
    user = User.query.get(user_id)
    if not user:
        return error_response(404, "User not found.", "NOT_FOUND")
    data = require_json()
    if data.get("role") in [r.value for r in RoleEnum]:
        user.role = data["role"]
    if data.get("isActive") is not None:
        user.is_active = bool(data["isActive"])
    if data.get("name"):
        user.name = str(data["name"])[:200]
    db.session.commit()
    return json_response(200, {"code": "OK", "data": user.to_dict(with_email=True)})


@bp.route("/users/<int:user_id>/reset-password", methods=["POST"])
@admin_required
def reset_password(user_id):
    """Admin-initiated password reset. Use when a user is locked out."""
    from app.api.errors import get_current_user, require_json
    from app.services.audit_service import record_action
    from app.utils.security import hash_password, validate_password
    user = User.query.get(user_id)
    if not user:
        return error_response(404, "User not found.", "NOT_FOUND")
    data = require_json()
    ok, errors = validate_password(str(data.get("newPassword", "")))
    if not ok:
        return error_response(400, "Invalid password.", "VALIDATION_ERROR", {"errors": errors})
    user.password_hash = hash_password(data["newPassword"])
    db.session.commit()
    admin = get_current_user()
    record_action(admin.id, admin.role, "password_reset", target_type="user", target_id=user.id,
                  details="Password reset by an administrator")
    return json_response(200, {"code": "OK",
                               "message": "Password reset. Share it securely and ask the user to change it."})


@bp.route("/users/<int:user_id>/deactivate", methods=["POST"])
@admin_required
def deactivate_user(user_id):
    from app.api.errors import get_current_user
    actor = get_current_user()
    user = User.query.get(user_id)
    if not user:
        return error_response(404, "User not found.", "NOT_FOUND")
    if actor and actor.id == user.id:
        return error_response(400, "You cannot deactivate your own account.", "VALIDATION_ERROR")
    user.is_active = False
    db.session.commit()
    return json_response(200, {"code": "OK", "message": "User deactivated."})


@bp.route("/activity", methods=["GET"])
@admin_required
def activity():
    limit = request.args.get("limit", 100)
    q = StaffAction.query.order_by(StaffAction.id.desc()).limit(min(int(limit), 500))
    items = [a.to_dict() for a in q.all()]
    return json_response(200, {"code": "OK", "data": {"items": items, "total": len(items)}})


@bp.route("/model-info", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def model_info():
    from app.config import Config
    from app.ai import inference
    info = {
        "modelVersion": Config.MODEL_ARCH,
        "architecture": Config.MODEL_ARCH,
        "inputSize": Config.MODEL_INPUT_SIZE,
        "device": Config.DEFAULT_DEVICE or "cpu",
        "numClasses": Config.NUM_CLASSES,
        "classes": inference.DR_CLASSES,
        "modelPath": str(Config.MODEL_PATH),
        "checkpointExists": Config.MODEL_PATH.exists(),
    }
    return json_response(200, {"code": "OK", "data": info})


@bp.route("/model-evaluation", methods=["GET"])
@admin_required
def model_evaluation():
    """Serve verified model evaluation results for the admin dashboard.

    Every value comes from a real evaluation run over the held-out labelled
    test set (see app.scripts.evaluate_model). Metrics that are genuinely
    unavailable are reported as unavailable — never estimated.
    """
    from app.services.evaluation_service import load_evaluation
    return json_response(200, {"code": "OK", "data": load_evaluation()})


@bp.route("/settings", methods=["GET"])
@admin_required
def settings():
    from app.config import Config
    return json_response(200, {"code": "OK", "data": {
        "maxContentLength": Config.MAX_CONTENT_LENGTH,
        "mailServer": Config.MAIL_SERVER,
        "mailPort": Config.MAIL_PORT,
        "mailUseTls": Config.MAIL_USE_TLS,
        "mailUsername": Config.MAIL_USERNAME,
        "mailPasswordConfigured": bool(Config.MAIL_PASSWORD),
        "mailDefaultSender": Config.MAIL_DEFAULT_SENDER,
        "modelPath": str(Config.MODEL_PATH),
        "modelArch": Config.MODEL_ARCH,
    }})


@bp.route("/health", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def health():
    from app.config import Config
    checks = {
        "database": "ok",
        "ai_model": "ok" if Config.MODEL_PATH.exists() else "missing_checkpoint",
    }
    try:
        db.session.execute(__import__("sqlalchemy").text("SELECT 1"))
    except Exception as exc:  # noqa: BLE001
        checks["database"] = f"error: {exc}"
    return json_response(200, {"code": "OK", "data": {
        "status": "healthy" if checks["database"] == "ok" else "degraded",
        "checks": checks,
    }})