"""Doctor review API — review queue, review workspace, decisions, treatment guidance.

Access control is enforced on the backend:

  * ``/queue`` and ``/<id>``      -> admin, doctor, staff (read-only for staff)
  * ``/<id>/start``               -> admin, doctor
  * ``/<id>/submit``              -> admin, doctor
  * ``/<id>/guidance`` (POST)     -> doctor ONLY (staff/operator can never approve)
"""
from flask import Blueprint, request

from app.api.errors import (
    auth_required, error_response, get_current_user, json_response, require_json,
)
from app.db import db
from app.models import Patient, RoleEnum, Screening
from app.services.review_service import (
    DECISIONS, review_workspace, save_treatment_guidance, start_review, submit_review,
)

bp = Blueprint("review", __name__)


def _doctor_blocked(user, screen):
    """Doctors may only access screenings for patients assigned to them."""
    return bool(
        user and user.role == RoleEnum.DOCTOR.value
        and screen and screen.patient and screen.patient.doctor_id != user.id
    )


def _load(screening_id):
    screen = Screening.query.get(screening_id)
    if not screen:
        return None, error_response(404, "Screening not found.", "NOT_FOUND")
    return screen, None


@bp.route("/queue", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def review_queue():
    """Screenings that still need a doctor decision."""
    user = get_current_user()
    q = Screening.query
    if user and user.role == RoleEnum.DOCTOR.value:
        q = q.join(Patient).filter(Patient.doctor_id == user.id)

    status = request.args.get("reviewStatus")
    if status:
        q = q.filter(Screening.review_status == status)
    else:
        q = q.filter(Screening.review_status.in_(("pending", "in_progress")))

    q = q.order_by(Screening.screening_date.desc())
    items = []
    for screen in q.all():
        data = screen.to_dict()
        items.append(data)
    return json_response(200, {"code": "OK", "data": {"items": items, "total": len(items)}})


@bp.route("/<int:screening_id>", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def get_review(screening_id):
    """Full review workspace: images, AI findings, history, review and guidance."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    return json_response(200, {"code": "OK", "data": review_workspace(screen, user)})


@bp.route("/<int:screening_id>/start", methods=["POST"])
@auth_required(["admin", "doctor"])
def begin_review(screening_id):
    """Move a screening into the Under Review state."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    review = start_review(screen, user)
    return json_response(200, {
        "code": "OK",
        "message": "Review started.",
        "data": {"review": review.to_dict(), "screening": screen.to_dict()},
    })


@bp.route("/<int:screening_id>/submit", methods=["POST"])
@auth_required(["admin", "doctor"])
def submit(screening_id):
    """Submit the doctor's decision: confirm / modify / reject / recapture."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")

    data = require_json()
    decision = str(data.get("decision") or data.get("status") or "").strip().lower()
    if decision not in DECISIONS:
        return error_response(
            400,
            "A valid review decision is required "
            "(confirmed, modified, rejected or recapture_required).",
            "VALIDATION_ERROR",
            {"errors": ["decision must be one of: " + ", ".join(DECISIONS)]},
        )

    try:
        review = submit_review(screen, user, decision, data)
    except ValueError as exc:
        return error_response(400, str(exc), "VALIDATION_ERROR", {"errors": [str(exc)]})

    return json_response(200, {
        "code": "OK",
        "message": "Doctor review recorded.",
        "data": {"review": review.to_dict(), "screening": screen.to_dict()},
    })


@bp.route("/<int:screening_id>/guidance", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def get_guidance(screening_id):
    """Read the doctor-authored treatment guidance (null when none exists)."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    guidance = screen.treatment_guidance
    return json_response(200, {
        "code": "OK",
        "data": {
            "guidance": guidance.to_dict() if guidance else None,
            "recorded": guidance is not None,
        },
    })


@bp.route("/<int:screening_id>/guidance", methods=["POST"])
@auth_required(["doctor"])
def save_guidance(screening_id):
    """Save and approve treatment guidance. Doctors only — never staff, never admin."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")

    data = require_json()
    try:
        guidance = save_treatment_guidance(screen, user, data)
    except ValueError as exc:
        return error_response(400, str(exc), "VALIDATION_ERROR", {"errors": [str(exc)]})

    return json_response(200, {
        "code": "OK",
        "message": "Treatment guidance saved.",
        "data": guidance.to_dict(),
    })


@bp.route("/<int:screening_id>/history", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def review_history(screening_id):
    """Previous screenings for the same patient (used by the review workspace)."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    workspace = review_workspace(screen, user)
    return json_response(200, {"code": "OK", "data": {"items": workspace["history"]}})
