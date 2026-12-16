"""Advanced screening-history service.

Builds the longitudinal view of one patient's screenings from the records that
already exist in SQLite. Nothing is created here — the service only reads.

Two rules shape the output:

  * **AI and doctor findings stay separate.** The AI prediction is reported
    under ``ai``; the doctor's verification is reported under ``verification``
    and only carries text that was genuinely recorded by a doctor.
  * **Honest verification.** A screening without a doctor review is reported
    as *not verified* — never as confirmed.
"""
from __future__ import annotations

from pathlib import PurePath

from app.models import (
    DECIDED_REVIEW_STATUSES, DoctorReview, Patient, Report, ReviewStatus, Screening,
)

#: The five DR grades, in the order the model uses.
DR_CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]


def _iso(value):
    return value.isoformat() if value else None


def _latest_review(screening: Screening):
    """The most recently updated doctor review for a screening (or None)."""
    reviews = list(screening.doctor_reviews or [])
    if not reviews:
        return None
    return max(reviews, key=lambda r: (r.updated_at or r.created_at))


def _ai_grade_confirmed(review: DoctorReview):
    """Whether the doctor explicitly confirmed the AI grade.

    Reviews written before the doctor-in-the-loop workflow existed never
    recorded this flag, so ``None`` ("not recorded") is returned for them
    instead of a misleading ``False``.
    """
    if review.ai_grade_confirmed:
        return True
    if review.decided_at or review.started_review_at or review.clinical_assessment:
        return bool(review.ai_grade_confirmed)
    return None


def _verification_block(screening: Screening) -> dict:
    """The doctor-verification part of a history entry.

    Only fields that were really recorded are populated. When no doctor has
    reviewed the screening, every doctor field stays ``None`` and
    ``verified`` is ``False``.
    """
    review = _latest_review(screening)
    block = {
        "reviewStatus": screening.review_status,
        "verified": False,
        "verifiedGrade": None,
        "verifiedGradeLabel": None,
        "aiGradeConfirmed": None,
        "doctorId": None,
        "doctorName": None,
        "reviewedAt": None,
        "observations": None,
        "reviewNotes": None,
        "clinicalAssessment": None,
        "recaptureReason": None,
        "guidanceApproved": False,
        "guidanceApprovedBy": None,
        "guidanceApprovedAt": None,
        "followUpDate": None,
    }
    if review is None:
        return block

    block.update({
        "verified": screening.review_status in DECIDED_REVIEW_STATUSES,
        "verifiedGrade": review.doctor_grade,
        "verifiedGradeLabel": review.doctor_grade_label,
        "aiGradeConfirmed": _ai_grade_confirmed(review),
        "doctorId": review.doctor_id,
        "doctorName": review.doctor.name if review.doctor else None,
        "reviewedAt": _iso(review.decided_at or review.updated_at or review.created_at),
        "observations": review.observations,
        "reviewNotes": review.review_notes,
        "clinicalAssessment": review.clinical_assessment,
        "recaptureReason": review.recapture_reason,
    })

    guidance = screening.treatment_guidance
    if guidance is not None:
        block["guidanceApproved"] = bool(guidance.approved_at or guidance.approved_by)
        block["guidanceApprovedBy"] = guidance.approver.name if guidance.approver else None
        block["guidanceApprovedAt"] = _iso(guidance.approved_at)
        block["followUpDate"] = _iso(guidance.follow_up_date)
    return block


def _ai_block(screening: Screening) -> dict | None:
    prediction = screening.prediction
    if prediction is None:
        return None
    return {
        "predictedClass": prediction.predicted_class,
        "classLabel": prediction.class_label,
        "confidence": prediction.confidence,
        "probabilities": prediction.probabilities,
        "imageQualityStatus": prediction.image_quality_status,
        "qualityScore": prediction.quality_score,
        "modelVersion": prediction.model_version,
    }


def _image_block(screening: Screening) -> dict:
    image_url = None
    if screening.image_path:
        image_url = f"/static/uploads/{PurePath(screening.image_path).name}"
    gradcam_url = None
    if screening.gradcam_path:
        gradcam_url = f"/static/gradcam/{PurePath(screening.gradcam_path).name}"
    enhanced_url = None
    if screening.enhanced_image_path:
        enhanced_url = f"/static/enhanced/{PurePath(screening.enhanced_image_path).name}"
    return {
        "url": image_url,
        "gradcamUrl": gradcam_url,
        "enhancedUrl": enhanced_url,
        "filename": screening.original_filename or screening.image_filename,
        "width": screening.image_width,
        "height": screening.image_height,
    }


def _report_block(screening: Screening) -> list:
    reports = (Report.query
               .filter_by(screening_id=screening.id)
               .order_by(Report.generated_at.desc())
               .all())
    return [
        {
            "id": r.id,
            "reportId": r.report_id,
            "fileName": r.file_name,
            "fileSize": r.file_size,
            "generatedAt": _iso(r.generated_at),
            "version": r.version,
            "previewUrl": f"/api/reports/{r.id}/preview",
            "downloadUrl": f"/api/reports/{r.id}/download",
        }
        for r in reports
    ]


def _history_entry(screening: Screening) -> dict:
    return {
        "id": screening.id,
        "screeningId": screening.screening_id,
        "screeningDate": _iso(screening.screening_date),
        "status": screening.status,
        "ai": _ai_block(screening),
        "verification": _verification_block(screening),
        "image": _image_block(screening),
        "reports": _report_block(screening),
    }


def _trend(values: list) -> str | None:
    """Compare the first and last grade of a progression series."""
    values = [v for v in values if v is not None]
    if len(values) < 2:
        return None
    first, last = values[0], values[-1]
    if last > first:
        return "worsened"
    if last < first:
        return "improved"
    return "stable"


def build_patient_history(patient: Patient) -> dict:
    """Assemble the full screening history for one patient."""
    screenings = (Screening.query
                  .filter_by(patient_id=patient.id)
                  .order_by(Screening.screening_date.desc())
                  .all())

    entries = [_history_entry(s) for s in screenings]
    chronological = list(reversed(entries))  # oldest first

    ai_grades = [e["ai"]["predictedClass"] if e["ai"] else None for e in chronological]
    doctor_grades = [e["verification"]["verifiedGrade"] for e in chronological]

    verified = [e for e in entries if e["verification"]["verified"]]
    pending = [e for e in entries
               if e["verification"]["reviewStatus"] in (ReviewStatus.PENDING.value,
                                                        ReviewStatus.IN_PROGRESS.value)]
    flagged = [e for e in entries
               if e["verification"]["reviewStatus"] in (ReviewStatus.REJECTED.value,
                                                        ReviewStatus.RECAPTURE.value)]

    summary = {
        "totalScreenings": len(entries),
        "verifiedCount": len(verified),
        "pendingCount": len(pending),
        "flaggedCount": len(flagged),
        "reportCount": sum(len(e["reports"]) for e in entries),
        "firstScreeningDate": entries[-1]["screeningDate"] if entries else None,
        "lastScreeningDate": entries[0]["screeningDate"] if entries else None,
        "aiStageTrend": _trend(ai_grades),
        "doctorStageTrend": _trend(doctor_grades),
        "latestAiGrade": (entries[0]["ai"]["classLabel"] if entries and entries[0]["ai"] else None),
        "latestVerifiedGrade": (entries[0]["verification"]["verifiedGradeLabel"]
                                if entries else None),
    }

    return {
        "patient": {
            "id": patient.id,
            "patientId": patient.patient_id,
            "name": patient.name,
            "age": patient.age,
            "gender": patient.gender,
            "doctorId": patient.doctor_id,
            "doctorName": patient.doctor.name if patient.doctor else None,
            "createdAt": _iso(patient.created_at),
        },
        "summary": summary,
        # Oldest first — the chronological progression timeline.
        "timeline": chronological,
        # Newest first — the record list.
        "screenings": entries,
        "classNames": list(DR_CLASS_NAMES),
    }
