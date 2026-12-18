"""Database models for DR Vision AI (SQLAlchemy, SQLite)."""
import enum
from datetime import datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text, Float, Index

from app.db import db


def utcnow():
    return datetime.now(timezone.utc)


class RoleEnum(enum.Enum):
    ADMIN = "admin"
    DOCTOR = "doctor"
    STAFF = "staff"  # Screening Assistant / Healthcare Staff


class ReviewStatus(enum.Enum):
    """Doctor-in-the-loop workflow states for a screening.

    Stage 4 adds two states to the original three. Existing rows keep their
    stored values ("pending", "confirmed", "rejected") — nothing is rewritten.
    """

    PENDING = "pending"                # Pending Doctor Review
    IN_PROGRESS = "in_progress"        # Under Review
    CONFIRMED = "confirmed"            # Confirmed by a doctor
    MODIFIED = "modified"              # Modified by Doctor (doctor grade differs)
    REJECTED = "rejected"              # Rejected by a doctor
    RECAPTURE = "recapture_required"   # Recapture Required


#: Every review status the application accepts, in workflow order.
REVIEW_STATUSES = (
    ReviewStatus.PENDING.value,
    ReviewStatus.IN_PROGRESS.value,
    ReviewStatus.CONFIRMED.value,
    ReviewStatus.MODIFIED.value,
    ReviewStatus.REJECTED.value,
    ReviewStatus.RECAPTURE.value,
)

#: Statuses that mean a doctor has actually acted on the screening.
DECIDED_REVIEW_STATUSES = (
    ReviewStatus.CONFIRMED.value,
    ReviewStatus.MODIFIED.value,
    ReviewStatus.REJECTED.value,
    ReviewStatus.RECAPTURE.value,
)


class ImageQualityStatus(enum.Enum):
    GOOD = "good"
    NEEDS_REVIEW = "needs_review"
    UNGRADABLE = "ungradable"


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    name = db.Column(String(200), nullable=False)
    email = db.Column(String(255), nullable=False, unique=True, index=True)
    phone = db.Column(String(30), nullable=True)
    role = db.Column(String(30), nullable=False, default=RoleEnum.STAFF.value, index=True)
    password_hash = db.Column(Text, nullable=False)
    is_active = db.Column(Boolean, default=True)
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    last_login_at = db.Column(DateTime(timezone=True), nullable=True)

    # Relationships
    staff_actions = db.relationship("StaffAction", back_populates="actor", lazy="dynamic")

    def set_role(self, role: str):
        self.role = RoleEnum(role).value

    @property
    def is_admin(self):
        return self.role == RoleEnum.ADMIN.value

    @property
    def is_doctor(self):
        return self.role == RoleEnum.DOCTOR.value

    @property
    def is_staff(self):
        return self.role == RoleEnum.STAFF.value

    def to_dict(self, with_email=False):
        d = {
            "id": self.id,
            "name": self.name,
            "email": self.email if with_email else None,
            "role": self.role,
            "is_active": bool(self.is_active),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "lastLoginAt": self.last_login_at.isoformat() if self.last_login_at else None,
        }
        return d

    def __repr__(self):
        return f"<User {self.id} {self.email} ({self.role})>"


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    patient_id = db.Column(String(30), nullable=False, unique=True, index=True)  # e.g. DRV-P0001
    name = db.Column(String(200), nullable=False)
    age = db.Column(Integer, nullable=True)
    gender = db.Column(String(20), nullable=True)  # Male / Female / Other
    phone = db.Column(String(30), nullable=True)
    email = db.Column(String(255), nullable=True)
    address = db.Column(Text, nullable=True)
    doctor_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    created_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Sync fields for offline-first support
    sync_status = db.Column(String(20), default="pending", nullable=False, index=True)  # pending/syncing/synced/failed/conflict
    synced_at = db.Column(DateTime(timezone=True), nullable=True)
    sync_error = db.Column(Text, nullable=True)
    version = db.Column(Integer, default=1, nullable=False)  # for conflict detection
    remote_id = db.Column(String(100), nullable=True, index=True)  # remote system ID

    doctor = db.relationship("User", foreign_keys=[doctor_id], lazy="joined")
    creator = db.relationship("User", foreign_keys=[created_by], lazy="joined")
    screenings = db.relationship("Screening", back_populates="patient", lazy="dynamic", order_by="Screening.screening_date.desc()")

    def to_dict(self):
        return {
            "id": self.id,
            "patientId": self.patient_id,
            "name": self.name,
            "age": self.age,
            "gender": self.gender,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "doctorId": self.doctor_id,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f"<Patient {self.patient_id} {self.name}>"


class Screening(db.Model):
    __tablename__ = "screenings"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(String(30), nullable=False, unique=True, index=True)  # e.g. DRV-S0001
    patient_id = db.Column(Integer, db.ForeignKey("patients.id"), nullable=False)
    uploaded_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    image_path = db.Column(Text, nullable=True)  # stored relative to UPLOAD_FOLDER
    image_filename = db.Column(String(255), nullable=True)
    original_filename = db.Column(String(255), nullable=True)
    image_width = db.Column(Integer, nullable=True)
    image_height = db.Column(Integer, nullable=True)
    screening_date = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    status = db.Column(String(30), default="completed", nullable=False, index=True)

    # AI prediction
    prediction_id = db.Column(Integer, db.ForeignKey("predictions.id"), nullable=True, unique=True)
    gradcam_path = db.Column(Text, nullable=True)
    # Display-only enhanced (CLAHE + denoise) preview. Never used for grading —
    # it is regenerated lazily from the stored original using the same
    # preprocessing helpers the model sees. NULL means "not generated yet".
    enhanced_image_path = db.Column(Text, nullable=True)

    # Doctor review
    review_status = db.Column(String(30), default=ReviewStatus.PENDING.value, nullable=False, index=True)
    reviewed_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(DateTime(timezone=True), nullable=True)
    doctor_notes = db.Column(Text, nullable=True)

    # Sync fields for offline-first support
    sync_status = db.Column(String(20), default="pending", nullable=False, index=True)  # pending/syncing/synced/failed/conflict
    synced_at = db.Column(DateTime(timezone=True), nullable=True)
    sync_error = db.Column(Text, nullable=True)
    version = db.Column(Integer, default=1, nullable=False)  # for conflict detection
    remote_id = db.Column(String(100), nullable=True, index=True)  # remote system ID

    patient = db.relationship("Patient", back_populates="screenings")
    prediction = db.relationship("Prediction", back_populates="screening")
    doctor_reviews = db.relationship("DoctorReview", back_populates="screening")
    treatment_guidance = db.relationship(
        "TreatmentGuidance", back_populates="screening", uselist=False,
    )
    guidance_record = db.relationship(
        "GuidanceRecord", back_populates="screening", uselist=False,
    )
    uploaded_by_user = db.relationship("User", foreign_keys=[uploaded_by], lazy="joined")

    @property
    def is_reviewed(self):
        return self.review_status in DECIDED_REVIEW_STATUSES

    @property
    def latest_review(self):
        """The most recently updated doctor review for this screening."""
        if not self.doctor_reviews:
            return None
        return max(self.doctor_reviews, key=lambda r: (r.updated_at or r.created_at or r.id))

    def to_dict(self, include_image_path=True):
        from pathlib import PurePath
        image_url = None
        if include_image_path and self.image_path:
            image_url = f"/static/uploads/{PurePath(self.image_path).name}"
        gradcam_url = None
        if include_image_path and self.gradcam_path:
            gradcam_url = f"/static/gradcam/{PurePath(self.gradcam_path).name}"
        gradcam_heatmap_url = None
        if include_image_path and self.gradcam_path:
            # The pure heatmap is stored next to the overlay with a
            # matching _heatmap suffix (see prediction_service).
            _name = PurePath(self.gradcam_path).name
            if _name.endswith("_overlay.png"):
                _hm = _name[: -len("_overlay.png")] + "_heatmap.png"
                from pathlib import Path as _Path
                from app.config import Config as _Config
                if (_Path(_Config.GRADCAM_FOLDER) / _hm).exists():
                    gradcam_heatmap_url = f"/static/gradcam/{_hm}"
        gradcam_explanation = None
        _pred = self.prediction
        if _pred is not None and _pred.preprocessing_json:
            try:
                import json as _json
                gradcam_explanation = _json.loads(_pred.preprocessing_json).get("gradcam_explanation")
            except Exception:  # noqa: BLE001
                gradcam_explanation = None
        enhanced_url = None
        if include_image_path and self.enhanced_image_path:
            enhanced_url = f"/static/enhanced/{PurePath(self.enhanced_image_path).name}"
        pred = self.prediction
        guidance = self.treatment_guidance
        record = self.guidance_record
        d = {
            "id": self.id,
            "screeningId": self.screening_id,
            "patientId": self.patient_id,
            "patientCode": self.patient.patient_id if self.patient else None,
            "patientName": self.patient.name if self.patient else None,
            "screeningDate": self.screening_date.isoformat() if self.screening_date else None,
            "status": self.status,
            "reviewStatus": self.review_status,
            "reviewedBy": self.reviewed_by,
            "reviewedAt": self.reviewed_at.isoformat() if self.reviewed_at else None,
            "imageFilename": self.original_filename or self.image_filename,
            "imageUrl": image_url,
            "imageWidth": self.image_width,
            "imageHeight": self.image_height,
            "gradcamPath": gradcam_url,
            "gradcamHeatmapPath": gradcam_heatmap_url,
            "gradcamExplanation": gradcam_explanation,
            "hasGradcam": bool(self.gradcam_path),
            "enhancedImageUrl": enhanced_url,
            "hasEnhancedImage": bool(self.enhanced_image_path),
            "prediction": {
                "predictedClass": pred.predicted_class,
                "classLabel": pred.class_label,
                "confidence": pred.confidence,
            } if pred else None,
            "doctorNotes": self.doctor_notes,
            "reviews": [r.to_dict() for r in self.doctor_reviews],
            "treatmentGuidance": guidance.to_dict() if guidance else None,
            "guidanceRecord": record.to_dict() if record else None,
        }
        return d


class Prediction(db.Model):
    __tablename__ = "predictions"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    model_version = db.Column(String(50), nullable=False, default="dr-lightweight-cnn-v1")
    model_arch = db.Column(String(50), nullable=False, default="dr-lightweight-cnn-v1")
    predicted_class = db.Column(Integer, nullable=False)
    class_label = db.Column(String(50), nullable=False)
    confidence = db.Column(Float, nullable=False)
    probabilities_json = db.Column(Text, nullable=False)  # JSON of [p0..p4]
    image_quality_status = db.Column(String(30), nullable=False, default="good")
    quality_score = db.Column(Float, nullable=True)
    preprocessing_json = db.Column(Text, nullable=True)
    inference_time_ms = db.Column(Float, nullable=True)
    device = db.Column(String(20), nullable=True)
    gradcam_error = db.Column(Text, nullable=True)  # honest failure note, if Grad-CAM failed
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # backref
    screening = db.relationship("Screening", back_populates="prediction", uselist=False)

    def to_dict(self):
        import json
        probs = json.loads(self.probabilities_json)
        gradcam_explanation = None
        if self.preprocessing_json:
            try:
                gradcam_explanation = json.loads(self.preprocessing_json).get("gradcam_explanation")
            except Exception:  # noqa: BLE001
                gradcam_explanation = None
        return {
            "id": self.id,
            "predictedClass": self.predicted_class,
            "classLabel": self.class_label,
            "confidence": self.confidence,
            "probabilities": probs,
            "imageQualityStatus": self.image_quality_status,
            "qualityScore": self.quality_score,
            "modelVersion": self.model_version,
            "modelArch": self.model_arch,
            "device": self.device,
            "inferenceTimeMs": self.inference_time_ms,
            "gradcamExplanation": gradcam_explanation,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }

    CLASS_NAMES = ["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR", "Proliferative DR"]

    @property
    def probabilities(self):
        import json
        return json.loads(self.probabilities_json or "[1.0, 0, 0, 0, 0]")

    @property
    def class_names(self):
        return self.CLASS_NAMES

    @property
    def image_quality(self):
        return {"status": self.image_quality_status or "unknown",
                "blurScore": self.quality_score,
                "illuminationScore": None,
                "fieldOfViewScore": None}


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    report_id = db.Column(String(30), nullable=False, unique=True, index=True)  # e.g. DRV-R0001
    screening_id = db.Column(Integer, db.ForeignKey("screenings.id"), nullable=False)
    patient_id = db.Column(Integer, db.ForeignKey("patients.id"), nullable=False)
    generated_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    file_path = db.Column(Text, nullable=False)
    file_name = db.Column(String(255), nullable=False)
    file_size = db.Column(Integer, nullable=True)
    version = db.Column(Integer, default=1, nullable=False)  # for conflict detection
    generated_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(DateTime(timezone=True), nullable=True)

    # Sync fields for offline-first support
    sync_status = db.Column(String(20), default="pending", nullable=False, index=True)  # pending/syncing/synced/failed/conflict
    synced_at = db.Column(DateTime(timezone=True), nullable=True)
    sync_error = db.Column(Text, nullable=True)
    remote_id = db.Column(String(100), nullable=True, index=True)  # remote system ID

    screening = db.relationship("Screening")
    patient = db.relationship("Patient")

    def to_dict(self):
        return {
            "id": self.id,
            "reportId": self.report_id,
            "screeningId": self.screening_id,
            "screeningCode": self.screening.screening_id if self.screening else None,
            "patientId": self.patient_id,
            "patientName": self.patient.name if self.patient else None,
            "patientCode": self.patient.patient_id if self.patient else None,
            "fileName": self.file_name,
            "fileSize": self.file_size,
            "version": self.version,
            "generatedAt": self.generated_at.isoformat() if self.generated_at else None,
            "downloadUrl": f"/static/reports/{self.file_name}",
            "previewUrl": f"/api/reports/{self.id}/preview",
        }


class DoctorReview(db.Model):
    __tablename__ = "doctor_reviews"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(Integer, db.ForeignKey("screenings.id"), nullable=False, index=True)
    doctor_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    status = db.Column(String(30), nullable=False, default="pending", index=True)  # confirmed / rejected / completed
    observations = db.Column(Text, nullable=True)
    referral_initiated = db.Column(Boolean, default=False)
    referral_recorded_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    referral_date = db.Column(DateTime(timezone=True), nullable=True)
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # ---- Stage 4: doctor-in-the-loop workflow fields ----
    # The doctor's own clinical assessment. Never auto-generated from the AI
    # prediction — it is only ever written by an authenticated doctor.
    clinical_assessment = db.Column(Text, nullable=True)
    # The DR grade the doctor assigned. Equals the AI grade when the doctor
    # confirmed the AI result, differs when the doctor modified it.
    doctor_grade = db.Column(Integer, nullable=True)
    doctor_grade_label = db.Column(String(50), nullable=True)
    # True only when the doctor explicitly confirmed the AI-predicted grade.
    ai_grade_confirmed = db.Column(Boolean, default=False)
    # Free-text review notes (in addition to `observations`).
    review_notes = db.Column(Text, nullable=True)
    # Why the image must be captured again.
    recapture_reason = db.Column(Text, nullable=True)
    # When the doctor opened the review (status -> Under Review).
    started_review_at = db.Column(DateTime(timezone=True), nullable=True)
    # When the doctor submitted a final decision.
    decided_at = db.Column(DateTime(timezone=True), nullable=True)

    screening = db.relationship("Screening", back_populates="doctor_reviews")
    doctor = db.relationship("User", foreign_keys=[doctor_id], back_populates="doctor_reviews")

    __table_args__ = (
        db.UniqueConstraint("screening_id", "doctor_id", name="uq_doctor_screening"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "screeningId": self.screening_id,
            "doctorId": self.doctor_id,
            "doctorName": self.doctor.name if self.doctor else None,
            "status": self.status,
            "observations": self.observations,
            "referralInitiated": bool(self.referral_initiated),
            "referralRecordedBy": self.referral_recorded_by,
            "referralDate": self.referral_date.isoformat() if self.referral_date else None,
            "clinicalAssessment": self.clinical_assessment,
            "doctorGrade": self.doctor_grade,
            "doctorGradeLabel": self.doctor_grade_label,
            "aiGradeConfirmed": bool(self.ai_grade_confirmed),
            "reviewNotes": self.review_notes,
            "recaptureReason": self.recapture_reason,
            "startedReviewAt": self.started_review_at.isoformat() if self.started_review_at else None,
            "decidedAt": self.decided_at.isoformat() if self.decided_at else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


class TreatmentGuidance(db.Model):
    """Doctor-authored treatment guidance for a screening.

    There is exactly one row per screening. It is created *only* when an
    authenticated doctor explicitly saves guidance — nothing is auto-populated
    and no medication or treatment is ever derived from an AI prediction.
    """

    __tablename__ = "treatment_guidance"
    id = db.Column(Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(Integer, db.ForeignKey("screenings.id"), nullable=False, unique=True, index=True)
    doctor_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    clinical_assessment = db.Column(Text, nullable=True)
    recommended_next_steps = db.Column(Text, nullable=True)
    follow_up_instructions = db.Column(Text, nullable=True)
    referral_recommended = db.Column(Boolean, default=False, nullable=False)
    referral_notes = db.Column(Text, nullable=True)
    follow_up_date = db.Column(db.Date, nullable=True)
    treatment_plan = db.Column(Text, nullable=True)

    # The doctor who approved this guidance.
    approved_by = db.Column(Integer, db.ForeignKey("users.id"), nullable=True)
    approved_at = db.Column(DateTime(timezone=True), nullable=True)

    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    screening = db.relationship("Screening", back_populates="treatment_guidance")
    doctor = db.relationship("User", foreign_keys=[doctor_id])
    approver = db.relationship("User", foreign_keys=[approved_by])

    def to_dict(self):
        return {
            "id": self.id,
            "screeningId": self.screening_id,
            "doctorId": self.doctor_id,
            "doctorName": self.doctor.name if self.doctor else None,
            "clinicalAssessment": self.clinical_assessment,
            "recommendedNextSteps": self.recommended_next_steps,
            "followUpInstructions": self.follow_up_instructions,
            "referralRecommended": bool(self.referral_recommended),
            "referralNotes": self.referral_notes,
            "followUpDate": self.follow_up_date.isoformat() if self.follow_up_date else None,
            "treatmentPlan": self.treatment_plan,
            "approvedBy": self.approved_by,
            "approvedByName": self.approver.name if self.approver else None,
            "approvedAt": self.approved_at.isoformat() if self.approved_at else None,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


class GuidanceRecord(db.Model):
    """Staff explanation record for one screening session.

    Records that the patient-preparation, procedure and post-screening
    guidance were actually explained by an authenticated staff member.
    Nothing is marked as explained automatically — the staff member has to
    tick each item explicitly.
    """

    __tablename__ = "guidance_records"
    id = db.Column(Integer, primary_key=True, autoincrement=True)
    screening_id = db.Column(Integer, db.ForeignKey("screenings.id"), nullable=False, unique=True, index=True)
    staff_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=False, index=True)

    pre_screening_explained = db.Column(Boolean, default=False, nullable=False)
    procedure_explained = db.Column(Boolean, default=False, nullable=False)
    post_screening_explained = db.Column(Boolean, default=False, nullable=False)
    # Only true when the acknowledgement was actually recorded.
    patient_acknowledged = db.Column(Boolean, default=False, nullable=False)
    patient_acknowledgement_note = db.Column(Text, nullable=True)
    # The language the instructions were explained in.
    language_explained = db.Column(String(10), nullable=True)
    notes = db.Column(Text, nullable=True)

    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    screening = db.relationship("Screening", back_populates="guidance_record")
    staff = db.relationship("User", foreign_keys=[staff_id])

    def to_dict(self):
        return {
            "id": self.id,
            "screeningId": self.screening_id,
            "staffId": self.staff_id,
            "staffName": self.staff.name if self.staff else None,
            "preScreeningExplained": bool(self.pre_screening_explained),
            "procedureExplained": bool(self.procedure_explained),
            "postScreeningExplained": bool(self.post_screening_explained),
            "patientAcknowledged": bool(self.patient_acknowledged),
            "patientAcknowledgementNote": self.patient_acknowledgement_note,
            "languageExplained": self.language_explained,
            "notes": self.notes,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "updatedAt": self.updated_at.isoformat() if self.updated_at else None,
        }


class Notification(db.Model):
    """A screening event notification shown in the notification bell.

    Notifications are *events*, not per-user copies. ``target_user_id`` and
    ``target_role`` decide who can see the event:

      * ``target_user_id`` set  -> only that user sees it,
      * ``target_role`` set     -> every user with that role sees it,
      * both NULL               -> every authenticated user sees it.

    The read state is stored separately in :class:`NotificationRead` so that a
    role-wide notification can be read by one user without being marked as
    read for everybody else.

    ``dedupe_key`` is unique: the same event is never stored twice.
    """

    __tablename__ = "notifications"

    #: Event types (kept short and stable — the UI maps them to labels).
    TYPE_SCREENING_COMPLETED = "screening_completed"
    TYPE_PENDING_DOCTOR_REVIEW = "pending_doctor_review"
    TYPE_DOCTOR_APPROVAL = "doctor_approval"
    TYPE_FLAGGED_FOR_REVIEW = "flagged_for_review"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    type = db.Column(String(50), nullable=False, index=True)
    title = db.Column(String(200), nullable=False)
    description = db.Column(Text, nullable=True)

    # The screening / patient the notification points at.
    screening_id = db.Column(Integer, db.ForeignKey("screenings.id"), nullable=True, index=True)
    patient_id = db.Column(Integer, db.ForeignKey("patients.id"), nullable=True, index=True)
    # In-app route the notification navigates to.
    link = db.Column(String(255), nullable=True)

    # Audience
    target_user_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    target_role = db.Column(String(30), nullable=True, index=True)

    # Who caused the event (e.g. the doctor who approved the result).
    actor_name = db.Column(String(200), nullable=True)

    # Unique per (event, audience) so an event is never duplicated.
    dedupe_key = db.Column(String(180), nullable=False, unique=True, index=True)

    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    screening = db.relationship("Screening")
    patient = db.relationship("Patient")

    # Sync fields for offline-first support
    sync_status = db.Column(String(20), default="pending", nullable=False, index=True)  # pending/syncing/synced/failed/conflict
    synced_at = db.Column(DateTime(timezone=True), nullable=True)
    sync_error = db.Column(Text, nullable=True)
    version = db.Column(Integer, default=1, nullable=False)  # for conflict detection
    remote_id = db.Column(String(100), nullable=True, index=True)  # remote system ID

    def to_dict(self, is_read: bool = False):
        return {
            "id": self.id,
            "type": self.type,
            "title": self.title,
            "description": self.description,
            "screeningId": self.screening_id,
            "screeningCode": self.screening.screening_id if self.screening else None,
            "patientId": self.patient_id,
            "patientCode": self.patient.patient_id if self.patient else None,
            "link": self.link,
            "actorName": self.actor_name,
            "isRead": bool(is_read),
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            # Offline-first sync fields
            "syncStatus": self.sync_status,
            "syncedAt": self.synced_at.isoformat() if self.synced_at else None,
            "syncError": self.sync_error,
            "version": self.version,
            "remoteId": self.remote_id,
        }


class NotificationRead(db.Model):
    """Records that one user has read one notification."""

    __tablename__ = "notification_reads"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    notification_id = db.Column(Integer, db.ForeignKey("notifications.id"), nullable=False, index=True)
    user_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    read_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)

    notification = db.relationship("Notification")
    user = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint("notification_id", "user_id", name="uq_notification_read"),
    )


class EmailLog(db.Model):
    __tablename__ = "email_logs"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    recipient = db.Column(String(255), nullable=False)
    subject = db.Column(String(500), nullable=True)
    report_id = db.Column(String(30), nullable=True)
    patient_id = db.Column(Integer, nullable=True)
    status = db.Column(String(20), nullable=False, index=True)  # sent / failed / queued
    error_message = db.Column(Text, nullable=True)
    retry_count = db.Column(Integer, default=0)
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "recipient": self.recipient,
            "subject": self.subject,
            "reportId": self.report_id,
            "patientId": self.patient_id,
            "status": self.status,
            "errorMessage": self.error_message,
            "retryCount": self.retry_count,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


class StaffAction(db.Model):
    """Audit trail of actions performed by staff (and other users)."""
    __tablename__ = "staff_actions"

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    actor_id = db.Column(Integer, db.ForeignKey("users.id"), nullable=False)
    actor_role = db.Column(String(30), nullable=False)
    action = db.Column(String(100), nullable=False)
    target_type = db.Column(String(50), nullable=True)  # patient, screening, report, user
    target_id = db.Column(String(50), nullable=True)
    details = db.Column(Text, nullable=True)
    created_at = db.Column(DateTime(timezone=True), default=utcnow, nullable=False)

    actor = db.relationship("User", back_populates="staff_actions")

    def to_dict(self):
        return {
            "id": self.id,
            "actorId": self.actor_id,
            "actorRole": self.actor_role,
            "action": self.action,
            "targetType": self.target_type,
            "targetId": self.target_id,
            "details": self.details,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
        }


# Indexes for performance
Index("idx_screenings_patient", Screening.patient_id)
Index("idx_screenings_review_status", Screening.review_status)
Index("idx_predictions_screening", Screening.prediction_id)
Index("idx_users_role", User.role)
Index("idx_patients_doctor", Patient.doctor_id)

# Relationship configured after DoctorReview exists (fixes ambiguous FKs).
User.doctor_reviews = db.relationship(
    "DoctorReview", foreign_keys=[DoctorReview.doctor_id],
    back_populates="doctor", lazy="dynamic",
)
