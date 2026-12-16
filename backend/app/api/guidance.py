"""Patient guidance API — preparation, staff assistance, post-screening guidance
and the staff explanation record.

Access control:
  * content + screening guidance  -> admin, doctor, staff (any signed-in user)
  * explanation record (write)    -> staff, admin  (the staff member who explained)
  * explanation record (read)     -> admin, doctor, staff

Clinical decisions are never made here: this module only records what staff
explained and returns the doctor-approved instructions that already exist.
"""
from flask import Blueprint, request

from app.api.errors import (
    auth_required, error_response, get_current_user, json_response, require_json,
)
from app.db import db
from app.models import GuidanceRecord, Patient, RoleEnum, Screening
from app.services import guidance_content
from app.services.audit_service import record_action
from app.utils.security import sanitize_string

bp = Blueprint("guidance", __name__)


def _doctor_blocked(user, screen):
    return bool(
        user and user.role == RoleEnum.DOCTOR.value
        and screen and screen.patient and screen.patient.doctor_id != user.id
    )


def _load(screening_id):
    screen = Screening.query.get(screening_id)
    if not screen:
        return None, error_response(404, "Screening not found.", "NOT_FOUND")
    return screen, None


@bp.route("/content", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def content():
    """The static patient-education content (phases A and B)."""
    return json_response(200, {
        "code": "OK",
        "data": {
            "preparation": {
                "intro": guidance_content.PREPARATION_INTRO,
                "points": guidance_content.PREPARATION_POINTS,
            },
            "procedure": {
                "intro": guidance_content.PROCEDURE_INTRO,
                "steps": guidance_content.PROCEDURE_STEPS,
            },
            "warningSignsTitle": guidance_content.WARNING_SIGNS_TITLE,
            "warningSigns": guidance_content.WARNING_SIGNS,
            "notADiagnosis": guidance_content.NOT_A_DIAGNOSIS,
        },
    })


@bp.route("/<int:screening_id>", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def screening_guidance(screening_id):
    """Post-screening guidance for one screening, based on its real outcome."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")

    prediction = screen.prediction
    guidance = screen.treatment_guidance
    outcome = guidance_content.outcome_guidance(screen, prediction, guidance)

    record = screen.guidance_record
    return json_response(200, {
        "code": "OK",
        "data": {
            "screeningId": screen.screening_id,
            "patientName": screen.patient.name if screen.patient else None,
            "reviewStatus": screen.review_status,
            "outcome": outcome,
            "explanationRecord": record.to_dict() if record else None,
            "doctorGuidanceRecorded": guidance is not None,
        },
    })


@bp.route("/<int:screening_id>/patient-summary", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def patient_summary(screening_id):
    """What the patient is told after the screening.

    Deliberately minimal: no patient identifiers, no contact details and no
    clinical data beyond the guidance text the patient needs.
    """
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")

    prediction = screen.prediction
    guidance = screen.treatment_guidance
    outcome = guidance_content.outcome_guidance(screen, prediction, guidance)
    return json_response(200, {
        "code": "OK",
        "data": {
            "headline": outcome["headline"],
            "meaning": outcome["meaning"],
            "whyDoctorVerification": outcome["whyDoctorVerification"],
            "nextSteps": outcome["nextSteps"],
            "urgency": outcome["urgency"],
            "notADiagnosis": outcome["notADiagnosis"],
            "warningSignsTitle": outcome["warningSignsTitle"],
            "warningSigns": outcome["warningSigns"],
        },
    })


@bp.route("/<int:screening_id>/record", methods=["GET"])
@auth_required(["admin", "doctor", "staff"])
def get_record(screening_id):
    """The staff explanation record for this screening (null when none exists)."""
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    record = screen.guidance_record
    return json_response(200, {
        "code": "OK",
        "data": {
            "record": record.to_dict() if record else None,
            "recorded": record is not None,
        },
    })


@bp.route("/<int:screening_id>/record", methods=["POST"])
@auth_required(["staff", "admin"])
def save_record(screening_id):
    """Record which guidance was actually explained, and by whom.

    Staff and admin only — a doctor cannot sign off on a staff explanation
    record, and no checkbox is ever ticked automatically.
    """
    user = get_current_user()
    screen, err = _load(screening_id)
    if err:
        return err

    data = require_json()

    def flag(name):
        # Only an explicit true marks a box as done.
        return data.get(name) is True

    record = GuidanceRecord.query.filter_by(screening_id=screen.id).first()
    if record is None:
        record = GuidanceRecord(screening_id=screen.id, staff_id=user.id)
        db.session.add(record)

    record.staff_id = user.id
    record.pre_screening_explained = flag("preScreeningExplained")
    record.procedure_explained = flag("procedureExplained")
    record.post_screening_explained = flag("postScreeningExplained")
    record.patient_acknowledged = flag("patientAcknowledged")
    record.patient_acknowledgement_note = sanitize_string(
        str(data.get("patientAcknowledgementNote") or ""), max_length=500,
        allow_newlines=True,
    ) or None
    record.language_explained = sanitize_string(
        str(data.get("languageExplained") or ""), max_length=10,
    ) or None
    record.notes = sanitize_string(
        str(data.get("notes") or ""), max_length=1000, allow_newlines=True,
    ) or None

    db.session.commit()

    record_action(user.id, user.role, "patient_guidance_recorded", target_type="screening",
                  target_id=screen.screening_id,
                  details=(
                    "Guidance record saved — pre:{}, procedure:{}, post:{}, "
                    "acknowledged:{}"
                  ).format(
                      record.pre_screening_explained, record.procedure_explained,
                      record.post_screening_explained, record.patient_acknowledged,
                  ))
    return json_response(200, {
        "code": "OK",
        "message": "Guidance record saved.",
        "data": record.to_dict(),
    })
