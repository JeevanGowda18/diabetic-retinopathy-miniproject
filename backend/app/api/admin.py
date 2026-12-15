"""Admin API: dashboards, doctor accounts, activity, system health, model info."""
from collections import Counter
from datetime import datetime, timedelta, timezone

from flask import Blueprint, request

from app.api.errors import admin_required, auth_required, error_response, json_response
from app.db import db
from app.models import (
    DoctorReview, Patient, Prediction, Report, RoleEnum, Screening, StaffAction, User,
)

bp = Blueprint("admin", __name__)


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
