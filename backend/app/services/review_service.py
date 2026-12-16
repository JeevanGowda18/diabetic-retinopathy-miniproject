"""Doctor-in-the-loop review service (Stage 4).

All writes to ``doctor_reviews`` / ``screenings.review_status`` and to
``treatment_guidance`` go through this module so the rules are enforced in
exactly one place:

  * a review is always attributed to the authenticated doctor account,
  * a decision is always timestamped,
  * treatment guidance is only ever created by a doctor who explicitly saves it,
  * nothing is ever derived automatically from the AI prediction.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from app.db import db
from app.models import (
    DECIDED_REVIEW_STATUSES, DoctorReview, ReviewStatus, Screening, TreatmentGuidance,
)
from app.services.audit_service import record_action
from app.utils.security import sanitize_string

#: The five DR grades, in the order the model uses.
DR_CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]

#: Decisions a doctor may submit.
DECISION_CONFIRM = "confirmed"
DECISION_MODIFY = "modified"
DECISION_REJECT = "rejected"
DECISION_RECAPTURE = "recapture_required"

DECISIONS = (DECISION_CONFIRM, DECISION_MODIFY, DECISION_REJECT, DECISION_RECAPTURE)

AUDIT_ACTION = {
    DECISION_CONFIRM: "doctor_review_confirmed",
    DECISION_MODIFY: "doctor_review_modified",
    DECISION_REJECT: "doctor_review_rejected",
    DECISION_RECAPTURE: "doctor_review_recapture_required",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _clean(value, max_length=4000, allow_newlines=True):
    if value is None:
        return None
    text = sanitize_string(str(value), max_length=max_length, allow_newlines=allow_newlines)
    return text or None


def _parse_date(value):
    """Parse an ISO date (YYYY-MM-DD) supplied by the doctor. None if invalid."""
    if value in (None, ""):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value)).date()
    except Exception:  # noqa: BLE001
        return None


def start_review(screening: Screening, doctor) -> DoctorReview:
    """Mark a screening as Under Review and attribute it to this doctor."""
    now = _now()
    review = (DoctorReview.query
              .filter_by(screening_id=screening.id, doctor_id=doctor.id)
              .first())
    if review is None:
        review = DoctorReview(screening_id=screening.id, doctor_id=doctor.id)
        db.session.add(review)
        review.status = ReviewStatus.IN_PROGRESS.value
        review.started_review_at = now
    elif screening.review_status == ReviewStatus.PENDING.value:
        review.status = ReviewStatus.IN_PROGRESS.value
        if review.started_review_at is None:
            review.started_review_at = now

    screening.review_status = ReviewStatus.IN_PROGRESS.value
    db.session.commit()
    record_action(doctor.id, doctor.role, "doctor_review_started", target_type="screening",
                  target_id=screening.screening_id,
                  details=f"Review opened by {doctor.name}")
    return review


def submit_review(screening: Screening, doctor, decision: str, payload: dict) -> DoctorReview:
    """Record the doctor's decision for a screening.

    ``decision`` must be one of :data:`DECISIONS`. The screening's
    ``review_status`` is updated to match, and an audit entry is written.
    """
    if decision not in DECISIONS:
        raise ValueError(f"Unknown review decision: {decision}")

    now = _now()
    prediction = screening.prediction
    ai_grade = prediction.predicted_class if prediction else None

    review = (DoctorReview.query
              .filter_by(screening_id=screening.id, doctor_id=doctor.id)
              .first())
    if review is None:
        review = DoctorReview(screening_id=screening.id, doctor_id=doctor.id)
        db.session.add(review)
        review.created_at = now

    if review.started_review_at is None:
        review.started_review_at = now

    review.status = decision
    review.decided_at = now
    review.updated_at = now

    review.observations = _clean(payload.get("observations"))
    review.review_notes = _clean(payload.get("reviewNotes"))
    review.clinical_assessment = _clean(payload.get("clinicalAssessment"))

    if decision == DECISION_CONFIRM:
        # The doctor explicitly confirmed the AI-predicted grade.
        review.ai_grade_confirmed = True
        review.doctor_grade = ai_grade
        review.doctor_grade_label = prediction.class_label if prediction else None
        review.recapture_reason = None
    elif decision == DECISION_MODIFY:
        # The doctor assigned their own grade, which may differ from the AI.
        doctor_grade = payload.get("doctorGrade")
        if doctor_grade is None or not str(doctor_grade).isdigit():
            raise ValueError("A doctor grade is required when modifying the assessment.")
        doctor_grade = int(doctor_grade)
        if doctor_grade < 0 or doctor_grade > 4:
            raise ValueError("Doctor grade must be between 0 and 4.")
        review.ai_grade_confirmed = (ai_grade is not None and doctor_grade == ai_grade)
        review.doctor_grade = doctor_grade
        review.doctor_grade_label = DR_CLASS_NAMES[doctor_grade]
        review.recapture_reason = None
    elif decision == DECISION_RECAPTURE:
        reason = _clean(payload.get("recaptureReason"))
        if not reason:
            raise ValueError("A reason is required when requesting a recapture.")
        review.recapture_reason = reason
        review.ai_grade_confirmed = False
        review.doctor_grade = None
        review.doctor_grade_label = None
    else:  # rejected
        review.ai_grade_confirmed = False
        review.doctor_grade = None
        review.doctor_grade_label = None
        review.recapture_reason = None

    # Referral flag (kept in step with the pre-existing behaviour).
    referral_initiated = bool(payload.get("referralInitiated", False))
    review.referral_initiated = referral_initiated
    review.referral_recorded_by = doctor.id if referral_initiated else review.referral_recorded_by
    review.referral_date = now if referral_initiated else review.referral_date

    screening.review_status = decision
    screening.reviewed_by = doctor.id
    screening.reviewed_at = now
    if payload.get("observations"):
        screening.doctor_notes = _clean(payload.get("observations"))
    elif decision in DECIDED_REVIEW_STATUSES:
        screening.doctor_notes = None

    db.session.commit()

    details = f"Doctor review recorded: {decision}"
    if review.doctor_grade_label:
        details += f" (grade {review.doctor_grade} — {review.doctor_grade_label})"
    record_action(doctor.id, doctor.role, AUDIT_ACTION[decision], target_type="screening",
                  target_id=screening.screening_id, details=details)

    # Stage 5: a doctor decision is a real event — notify the admin dashboard
    # (and the staff member who ran the screening). The notification service
    # deduplicates, so re-submitting the same decision cannot spam users.
    try:
        from app.services.notification_service import notify_doctor_decision
        notify_doctor_decision(screening, doctor, decision)
    except Exception:  # noqa: BLE001
        # The review itself is already committed; a notification failure must
        # never undo the doctor's decision.
        db.session.rollback()
    return review


def save_treatment_guidance(screening: Screening, doctor, payload: dict) -> TreatmentGuidance:
    """Create or update the doctor-authored treatment guidance for a screening.

    This is only ever called from a doctor-authorised endpoint. It never
    derives any text from the AI prediction — every field is written exactly
    as the doctor supplied it.
    """
    now = _now()
    guidance = TreatmentGuidance.query.filter_by(screening_id=screening.id).first()
    if guidance is None:
        guidance = TreatmentGuidance(screening_id=screening.id, doctor_id=doctor.id)
        db.session.add(guidance)
        guidance.created_at = now

    guidance.doctor_id = doctor.id
    guidance.clinical_assessment = _clean(payload.get("clinicalAssessment"))
    guidance.recommended_next_steps = _clean(payload.get("recommendedNextSteps"))
    guidance.follow_up_instructions = _clean(payload.get("followUpInstructions"))
    guidance.referral_recommended = bool(payload.get("referralRecommended", False))
    guidance.referral_notes = _clean(payload.get("referralNotes"))
    guidance.treatment_plan = _clean(payload.get("treatmentPlan"))

    follow_up = _parse_date(payload.get("followUpDate"))
    guidance.follow_up_date = follow_up

    guidance.approved_by = doctor.id
    guidance.approved_at = now
    guidance.updated_at = now

    db.session.commit()

    record_action(doctor.id, doctor.role, "treatment_guidance_saved", target_type="screening",
                  target_id=screening.screening_id,
                  details="Treatment guidance saved and approved by the reviewing doctor")
    return guidance


def review_workspace(screening: Screening, user=None) -> dict:
    """Assemble the full doctor-review payload for one screening."""
    from pathlib import PurePath

    # Build the display-only enhanced preview if it does not exist yet.
    # This is a pure visual aid — it never touches the model, Grad-CAM or the
    # image-quality assessment. Failures are reported honestly.
    enhanced_error = None
    if not screening.enhanced_image_path:
        from app.services.enhanced_image_service import ensure_enhanced_image
        path, err = ensure_enhanced_image(screening)
        if path:
            screening.enhanced_image_path = path
            db.session.commit()
        else:
            enhanced_error = err

    prediction = screening.prediction
    patient = screening.patient
    review = screening.latest_review
    guidance = screening.treatment_guidance
    record = screening.guidance_record

    history = []
    if patient is not None:
        for other in (patient.screenings or []):
            if other.id == screening.id:
                continue
            history.append({
                "id": other.id,
                "screeningId": other.screening_id,
                "screeningDate": other.screening_date.isoformat() if other.screening_date else None,
                "reviewStatus": other.review_status,
                "predictedClass": other.prediction.predicted_class if other.prediction else None,
                "classLabel": other.prediction.class_label if other.prediction else None,
                "confidence": other.prediction.confidence if other.prediction else None,
                "imageUrl": (f"/static/uploads/{PurePath(other.image_path).name}"
                             if other.image_path else None),
                "gradcamPath": (f"/static/gradcam/{PurePath(other.gradcam_path).name}"
                                if other.gradcam_path else None),
            })

    return {
        "screening": screening.to_dict(),
        "patient": patient.to_dict() if patient else None,
        "prediction": prediction.to_dict() if prediction else None,
        "review": review.to_dict() if review else None,
        "reviews": [r.to_dict() for r in screening.doctor_reviews],
        "treatmentGuidance": guidance.to_dict() if guidance else None,
        "guidanceRecord": record.to_dict() if record else None,
        "history": history,
        "aiGrade": prediction.predicted_class if prediction else None,
        "aiGradeLabel": prediction.class_label if prediction else None,
        "canReview": bool(user and user.role in ("doctor", "admin")),
        "canSaveGuidance": bool(user and user.role == "doctor"),
        "classNames": list(DR_CLASS_NAMES),
        "enhancedImageError": enhanced_error,
    }
