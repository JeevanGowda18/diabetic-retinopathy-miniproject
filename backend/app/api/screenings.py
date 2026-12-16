"""Screenings API — image upload, screening creation, doctor review, referral tracking."""
import os
from pathlib import Path

from flask import Blueprint, request

from app.api.errors import (
    auth_required, error_response, json_response, require_json, validate_input,
)
from app.config import Config
from app.db import db
from app.models import DoctorReview, Patient, Prediction, ReviewStatus, RoleEnum, Screening, User
from app.services.audit_service import record_action
from app.services.prediction_service import run_prediction
from app.utils.security import (
    generate_id, sanitize_string, is_safe_upload_extension,
)

bp = Blueprint("screenings", __name__)


def _doctor_blocked(user, screen):
    """Doctors may only access screenings for patients assigned to them."""
    return bool(
        user and user.role == RoleEnum.DOCTOR.value
        and screen and screen.patient and screen.patient.doctor_id != user.id
    )


def _extract_file():
    if "file" not in request.files:
        return None
    f = request.files["file"]
    if not f or not f.filename:
        return None
    return f


@bp.route("/upload", methods=["POST"])
@auth_required(["admin", "doctor", "staff"])
def upload_image():
    """
    Upload a fundus image. Returns the stored relative path + image URL
    so the frontend can display it immediately (avoids the classic
    blank-preview bug when paths/CORS are wrong).
    """
    from app.api.errors import get_current_user
    user = get_current_user()
    patient_id = request.form.get("patientId")
    f = _extract_file()
    if f is None:
        return error_response(400, "No image file provided. Please select a file to upload.",
                              "VALIDATION_ERROR", {"errors": ["file is required"]})
    if not patient_id or not str(patient_id).isdigit():
        return error_response(400, "patientId is required.", "VALIDATION_ERROR",
                              {"errors": ["patientId is required"]})
    patient = Patient.query.get(int(patient_id))
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")

    # Size check
    content_length = request.content_length or 0
    if content_length > Config.MAX_CONTENT_LENGTH:
        return error_response(413, "Image file too large.", "FILE_TOO_LARGE")

    # Extension check
    if not is_safe_upload_extension(f.filename):
        return error_response(400, "Only JPEG, JPG and PNG images are supported.",
                              "VALIDATION_ERROR", {"errors": ["Invalid file type"]})

    folder = Path(Config.UPLOAD_FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    stored_name, display_name = _unique_name(folder, f.filename)
    # Prefix with the internal patient id so a later /start can safely
    # auto-select the most recent upload belonging to this patient.
    stored_name = f"p{patient.id}_{stored_name}"
    path = folder / stored_name

    # Read and store
    data = f.read()
    if not data:
        return error_response(400, "Uploaded file is empty.", "VALIDATION_ERROR", {"errors": ["empty file"]})
    with open(path, "wb") as out:
        out.write(data)

    # Validate decodable image with OpenCV (prevents silent corruption)
    try:
        import cv2
        img = cv2.imread(str(path))
        if img is None or img.size == 0:
            path.unlink(missing_ok=True)
            return error_response(400, "Could not decode the uploaded image. Please try another file.",
                                  "VALIDATION_ERROR", {"errors": ["invalid image format"]})
        h, w = img.shape[:2]
    except Exception as exc:  # noqa: BLE001
        path.unlink(missing_ok=True)
        return error_response(400, f"Could not decode the uploaded image: {exc}",
                              "VALIDATION_ERROR", {"errors": ["invalid image format"]})

    image_url = f"/static/uploads/{stored_name}"
    record_action(user.id, user.role, "image_uploaded", target_type="patient",
                  target_id=patient.patient_id, details=f"Uploaded fundus image {display_name}")
    return json_response(200, {
        "code": "OK",
        "message": f"Image '{display_name}' uploaded successfully.",
        "data": {
            "fileName": stored_name,
            "originalFilename": display_name,
            "imageUrl": image_url,
            "imagePath": stored_name,
            "width": int(w),
            "height": int(h),
            "sizeBytes": len(data),
        },
    })


def _unique_name(folder, original):
    from app.utils.security import generate_unique_filename
    return generate_unique_filename(folder, original)


@bp.route("/start", methods=["POST"])
@auth_required(["admin", "doctor", "staff"])
def start_screening():
    """
    Create a Screening record for a patient's already-uploaded image
    and (if requested) immediately run the real AI pipeline.
    """
    from app.api.errors import get_current_user
    user = get_current_user()
    data = require_json()
    ok, errors = validate_input(data, ["patientId"])
    if ok and data.get("patientId") and not str(data["patientId"]).isdigit():
        errors.append("Invalid patientId.")
    if errors:
        return error_response(400, "Invalid screening request.", "VALIDATION_ERROR", {"errors": errors})

    patient = Patient.query.get(int(data["patientId"]))
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")

    # Resolve the image: client-provided path, or the patient's latest upload
    folder = Path(Config.UPLOAD_FOLDER)
    rel = str(data.get("imagePath") or "").lstrip("/")
    if rel.startswith("static/uploads/"):
        rel = rel[len("static/uploads/"):]
    if rel:
        path = folder / Path(rel).name
        if not path.exists():
            return error_response(404, "Uploaded image not found. Please re-upload the image.", "NOT_FOUND")
    else:
        # Auto-select this patient's most recent upload. Uploaded files are
        # stored as "p<patientId>_<name>"; only those are considered.
        folder = Path(Config.UPLOAD_FOLDER)
        candidates = sorted(
            folder.glob(f"p{patient.id}_*"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if folder.exists() else []
        if candidates and candidates[0].is_file():
            path = candidates[0]
        else:
            return error_response(400, "No uploaded image found for this patient. Please upload a fundus image first.",
                                  "VALIDATION_ERROR", {"errors": ["image required"]})

    screen = Screening(
        screening_id=generate_id("S"),
        patient_id=patient.id,
        uploaded_by=user.id if user else None,
        image_path=str(path),
        image_filename=Path(path).name,
        original_filename=Path(path).name,
        image_width=data.get("width"),
        image_height=data.get("height"),
        status="started",
        # Stage 4: every new screening starts in "Pending Doctor Review".
        # The AI result is never presented as a confirmed diagnosis.
        review_status=ReviewStatus.PENDING.value,
    )
    db.session.add(screen)
    db.session.commit()
    record_action(user.id, user.role, "screening_started", target_type="screening",
                  target_id=screen.screening_id, details=f"Started screening for patient {patient.patient_id}")

    if data.get("runAI") is False:
        return json_response(201, {"code": "OK", "data": screen.to_dict()})

    # Run the real AI pipeline (inference + Grad-CAM)
    try:
        prediction = run_prediction(screen.id)
    except RuntimeError as exc:
        screen.status = "failed"
        db.session.commit()
        return error_response(503, str(exc), "MODEL_UNAVAILABLE")
    except FileNotFoundError as exc:
        screen.status = "failed"
        db.session.commit()
        return error_response(404, str(exc), "NOT_FOUND")
    except Exception as exc:  # noqa: BLE001
        screen.status = "failed"
        db.session.commit()
        return error_response(500, f"AI screening failed: {exc}", "SCREENING_FAILED")
    db.session.refresh(screen)

    # Stage 5: a completed screening raises two real events — the screening
    # finished, and it is now waiting for a doctor. Both notifications are
    # deduplicated by the notification service.
    from app.services.notification_service import (
        notify_pending_doctor_review, notify_screening_completed,
    )
    try:
        notify_screening_completed(screen, actor=user)
        notify_pending_doctor_review(screen, actor=user)
    except Exception:  # noqa: BLE001
        # A notification problem must never lose a completed screening.
        db.session.rollback()

    return json_response(201, {
        "code": "OK",
        "message": "Screening completed with AI inference.",
        "data": {
            **screen.to_dict(),
            "prediction": prediction.to_dict(),
        },
    })


@bp.route("/<int:screening_id>", methods=["GET"])
@auth_required()
def get_screening(screening_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    screen = Screening.query.get(screening_id)
    if not screen:
        return error_response(404, "Screening not found.", "NOT_FOUND")
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    return json_response(200, {"code": "OK", "data": screen.to_dict()})


@bp.route("/<int:screening_id>/prediction", methods=["GET"])
@auth_required()
def get_prediction(screening_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    screen = Screening.query.get(screening_id)
    if not screen:
        return error_response(404, "Screening not found.", "NOT_FOUND")
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    if not screen.prediction:
        return error_response(404, "No prediction available for this screening.", "NOT_FOUND")
    return json_response(200, {"code": "OK", "data": screen.prediction.to_dict()})


@bp.route("/<int:screening_id>/review", methods=["POST"])
@auth_required(["admin", "doctor"])
def doctor_review(screening_id):
    """Legacy review endpoint, kept for backwards compatibility.

    Delegates to the Stage 4 review service so the status transitions,
    timestamps, attribution and audit trail are identical whichever endpoint
    the client uses. New code should use ``POST /api/review/<id>/submit``.
    """
    from app.api.errors import get_current_user
    user = get_current_user()
    screen = Screening.query.get(screening_id)
    if not screen:
        return error_response(404, "Screening not found.", "NOT_FOUND")
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")

    data = require_json()
    status = str(data.get("status") or "confirmed").strip().lower()
    if status not in ("confirmed", "rejected", "modified", "recapture_required"):
        status = "confirmed"

    from app.services.review_service import submit_review
    try:
        review = submit_review(screen, user, status, data)
    except ValueError as exc:
        return error_response(400, str(exc), "VALIDATION_ERROR", {"errors": [str(exc)]})

    return json_response(200, {"code": "OK", "message": "Doctor review saved.", "data": review.to_dict()})


@bp.route("/<int:screening_id>/referral", methods=["POST"])
@auth_required(["admin", "doctor", "staff"])
def record_referral(screening_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    screen = Screening.query.get(screening_id)
    if not screen:
        return error_response(404, "Screening not found.", "NOT_FOUND")
    if _doctor_blocked(user, screen):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    review = DoctorReview.query.filter_by(screening_id=screen.id).first()
    if not review:
        review = DoctorReview(screening_id=screen.id, doctor_id=user.id)
        db.session.add(review)
    review.referral_initiated = True
    from datetime import datetime, timezone
    review.referral_date = datetime.now(timezone.utc)
    db.session.commit()
    record_action(user.id, user.role, "referral_initiated", target_type="screening",
                  target_id=screen.screening_id, details="Referral recorded")
    return json_response(200, {"code": "OK", "data": review.to_dict()})


@bp.route("/list", methods=["GET"])
@auth_required()
def list_screenings():
    from app.api.errors import get_current_user
    user = get_current_user()
    q = Screening.query
    if user and user.role == RoleEnum.DOCTOR.value:
        q = q.join(Patient).filter(Patient.doctor_id == user.id)
    patient_id = request.args.get("patientId")
    if patient_id and str(patient_id).isdigit():
        q = q.filter(Screening.patient_id == int(patient_id))
    review_status = request.args.get("reviewStatus")
    if review_status:
        q = q.filter(Screening.review_status == review_status)
    q = q.order_by(Screening.screening_date.desc())
    result = {"items": [s.to_dict() for s in q.all()]}
    return json_response(200, {"code": "OK", "data": result})
