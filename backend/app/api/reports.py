"""Reports API — generate, download, list, and email reports."""
import os
from pathlib import Path

from flask import Blueprint, jsonify, request, send_from_directory

from app.api.errors import (
    auth_required, error_response, json_response, require_json,
)
from app.config import Config
from app.db import db
from app.models import DoctorReview, Patient, Report, Screening
from app.utils.security import normalize_email, validate_email
from app.api.errors import validate_input

bp = Blueprint("reports", __name__)


@bp.route("/generate", methods=["POST"])
@auth_required(["admin", "doctor", "staff"])
def generate():
    from app.api.errors import get_current_user
    user = get_current_user()
    data = require_json()
    ok, errors = validate_input(data, ["screeningId"])
    if not str(data.get("screeningId", "")).isdigit():
        errors.append("screeningId must be a number.")
    if errors:
        return error_response(400, "Invalid request.", "VALIDATION_ERROR", {"errors": errors})
    screen = Screening.query.get(int(data["screeningId"]))
    if not screen:
        return error_response(404, "Screening not found.", "NOT_FOUND")
    if user.role == "doctor" and (not screen.patient or screen.patient.doctor_id != user.id):
        return error_response(403, "This screening belongs to another doctor's patient.", "FORBIDDEN")
    try:
        from app.services.report_service import generate_report
        review = DoctorReview.query.filter_by(screening_id=screen.id) \
            .order_by(DoctorReview.updated_at.desc()).first()
        report = generate_report(screen, doctor_review=review)
    except Exception as exc:  # noqa: BLE001
        return error_response(500, f"Report generation failed: {exc}", "REPORT_FAILED",
                              {"details": str(exc)})
    return json_response(201, {
        "code": "OK",
        "message": "Report generated.",
        "data": {
            **report.to_dict(),
            "downloadUrl": f"/static/reports/{report.file_name}",
        },
    })


@bp.route("/<int:report_id>/download", methods=["GET"])
@auth_required()
def download(report_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    rep = Report.query.get(report_id)
    if not rep:
        return error_response(404, "Report not found.", "NOT_FOUND")
    if user and user.role == "doctor" and (not rep.patient or rep.patient.doctor_id != user.id):
        return error_response(403, "This report belongs to another doctor's patient.", "FORBIDDEN")
    folder = Path(Config.REPORT_FOLDER)
    path = folder / rep.file_name
    if not path.exists():
        return error_response(404, "Report file missing on disk.", "NOT_FOUND")
    return send_from_directory(str(folder), rep.file_name, as_attachment=True)


@bp.route("/<int:report_id>/preview", methods=["GET"])
@auth_required()
def preview(report_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    rep = Report.query.get(report_id)
    if not rep:
        return error_response(404, "Report not found.", "NOT_FOUND")
    if user and user.role == "doctor" and (not rep.patient or rep.patient.doctor_id != user.id):
        return error_response(403, "This report belongs to another doctor's patient.", "FORBIDDEN")
    folder = Path(Config.REPORT_FOLDER)
    path = folder / rep.file_name
    if not path.exists():
        return error_response(404, "Report file missing on disk.", "NOT_FOUND")
    return send_from_directory(str(folder), rep.file_name, as_attachment=False,
                               mimetype="application/pdf")


@bp.route("/list", methods=["GET"])
@auth_required()
def list_reports():
    from app.api.errors import get_current_user
    user = get_current_user()
    patient_id = request.args.get("patientId")
    q = Report.query
    if user and user.role == "doctor":
        q = q.join(Patient, Report.patient_id == Patient.id).filter(Patient.doctor_id == user.id)
    if patient_id and str(patient_id).isdigit():
        q = q.filter(Report.patient_id == int(patient_id))
    q = q.order_by(Report.generated_at.desc())
    items = [r.to_dict() for r in q.all()]
    return json_response(200, {"code": "OK", "data": {"items": items, "total": len(items)}})


@bp.route("/<int:report_id>/email", methods=["POST"])
@auth_required(["admin", "doctor", "staff"])
def send_email(report_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    rep = Report.query.get(report_id)
    if not rep:
        return error_response(404, "Report not found.", "NOT_FOUND")
    if user.role == "doctor" and (not rep.patient or rep.patient.doctor_id != user.id):
        return error_response(403, "This report belongs to another doctor's patient.", "FORBIDDEN")
    data = require_json()
    recipient = str(data.get("recipient", "")).strip()
    ok, errors = validate_input(data, ["recipient"])
    if not validate_email(recipient):
        errors.append("Please enter a valid recipient email address.")
    if errors:
        return error_response(400, "Invalid request.", "VALIDATION_ERROR", {"errors": errors})

    screen = Screening.query.get(rep.screening_id)
    patient_name = screen.patient.name if screen and screen.patient else "N/A"
    from app.services.email_service import send_screening_report_email
    result = send_screening_report_email(
        recipient=normalize_email(recipient),
        screening_id=screen.screening_id if screen else "N/A",
        report_id=rep.report_id,
        patient_name=patient_name,
        generated_at=rep.generated_at.isoformat() if rep.generated_at else "",
        pdf_path=rep.file_path,
        patient_id=screen.patient_id if screen else None,
        log_entry=True,
    )
    status_code = 200 if result["status"] == "sent" else 400
    return json_response(status_code, {"code": "OK" if result["status"] == "sent" else "EMAIL_FAILED",
                                       "message": result["message"],
                                       "data": result})


@bp.route("/email-logs", methods=["GET"])
@auth_required(["admin", "staff"])
def email_logs():
    from app.models import EmailLog
    q = EmailLog.query.order_by(EmailLog.id.desc())
    status = request.args.get("status")
    if status:
        q = q.filter(EmailLog.status == status)
    items = [l.to_dict() for l in q.limit(100).all()]
    return json_response(200, {"code": "OK", "data": {"items": items, "total": len(items)}})
