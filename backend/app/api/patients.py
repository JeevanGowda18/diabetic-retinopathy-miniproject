"""Patient management API."""
from flask import Blueprint, request

from sqlalchemy import or_, desc, func

from app.api.errors import (
    auth_required, create_access_token, error_response, json_response,
    require_json, validate_input,
)
from app.db import db
from app.models import Patient, RoleEnum, Screening, User
from app.services.audit_service import record_action
from app.utils.security import (
    generate_id, normalize_email, sanitize_string, validate_email,
)

bp = Blueprint("patients", __name__)

DOCTOR_ROLES = [RoleEnum.ADMIN.value, RoleEnum.DOCTOR.value]
STAFF_ROLES = [RoleEnum.ADMIN.value, RoleEnum.STAFF.value]


def _validate_patient_form(data):
    ok, errors = validate_input(data, ["name"])
    if data.get("name") and not validate_input(data, ["name"])[0]:
        errors.append("Name is too long or invalid.")
    if data.get("email") and not validate_email(data.get("email")):
        errors.append("Please enter a valid email address.")
    if data.get("age") is not None:
        try:
            age = int(data["age"])
            if age < 0 or age > 150:
                errors.append("Age must be between 0 and 150.")
        except (TypeError, ValueError):
            errors.append("Age must be a valid number.")
    if data.get("gender") and data["gender"].lower() not in ("male", "female", "other", "prefer not to say"):
        errors.append("Please select a valid gender option.")
    return errors


@bp.route("/", methods=["GET"])
@bp.route("", methods=["GET"])
@auth_required()
def list_patients():
    from app.api.errors import get_current_user
    user = get_current_user()
    q = db.session.query(Patient)
    # Doctor-centric users see their own patients; admins/staff see all
    if user and user.role == RoleEnum.DOCTOR.value:
        q = q.filter(Patient.doctor_id == user.id)
    # Search
    search = (request.args.get("search") or "").strip()
    if search:
        like = f"%{search.lower()}%"
        q = q.filter(or_(Patient.name.ilike(like), Patient.phone.ilike(like),
                            Patient.patient_id.ilike(like), Patient.email.ilike(like),
                            Patient.address.ilike(like)))
    # Filters
    gender = request.args.get("gender")
    if gender:
        q = q.filter(Patient.gender.ilike(gender))
    doctor_id = request.args.get("doctorId")
    if doctor_id and str(doctor_id).isdigit():
        q = q.filter(Patient.doctor_id == int(doctor_id))
    sort = request.args.get("sort", "created_at.desc")
    direction = "desc" if sort.endswith(".desc") else "asc"
    sort_field = sort.split(".")[0]
    if sort_field in ("created_at", "age", "patient_id"):
        q = q.order_by(getattr(Patient, sort_field) if direction == "asc"
                       else desc(getattr(Patient, sort_field)))
    from app.api.errors import paginate
    result = paginate(q, page=request.args.get("page", 1), per_page=request.args.get("perPage", 20))
    # Attach screening counts
    for item in result["items"]:
        patient = Patient.query.get(item["id"])
        if patient:
            item["screeningsCount"] = Screening.query.filter_by(patient_id=patient.id).count()
    return json_response(200, {"code": "OK", "data": result})


@bp.route("/doctors", methods=["GET"])
@auth_required()
def list_doctors():
    """Doctors (and admins) available for patient assignment."""
    users = User.query.filter(
        User.role.in_([RoleEnum.DOCTOR.value, RoleEnum.ADMIN.value]),
        User.is_active.is_(True),
    ).order_by(User.name).all()
    return json_response(200, {"code": "OK", "data": {
        "items": [{"id": u.id, "name": u.name, "role": u.role} for u in users]
    }})


@bp.route("/<int:patient_id>", methods=["GET"])
@auth_required()
def get_patient(patient_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    patient = Patient.query.get(patient_id)
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")
    if user and user.role == RoleEnum.DOCTOR.value and patient.doctor_id != user.id:
        return error_response(403, "You can only view patients assigned to you.", "FORBIDDEN")
    return json_response(200, {"code": "OK", "data": patient.to_dict()})


@bp.route("/", methods=["POST"])
@bp.route("", methods=["POST"])
@auth_required(DOCTOR_ROLES + STAFF_ROLES)
def create_patient():
    from app.api.errors import get_current_user
    user = get_current_user()
    data = require_json()
    errors = _validate_patient_form(data)
    name = sanitize_string(str(data.get("name", "")))

    # Prevent duplicate registration (case-insensitive name + same phone when provided)
    phone = sanitize_string(str(data.get("phone", "") or ""))
    dup = Patient.query.filter(func.lower(Patient.name) == name.lower())
    if phone:
        dup = dup.filter(or_(func.lower(Patient.phone) == phone.lower()))
    if dup.first():
        errors.append("A patient with a similar name/phone is already registered.")
    if errors:
        return error_response(400, "Invalid patient data.", "VALIDATION_ERROR", {"errors": errors})

    # A doctor registering a patient without choosing a colleague owns the record.
    doctor_id = int(data["doctorId"]) if data.get("doctorId") else None
    if doctor_id is None and user and user.role == RoleEnum.DOCTOR.value:
        doctor_id = user.id

    patient = Patient(
        patient_id=generate_id("P"),
        name=name,
        age=int(data["age"]) if data.get("age") is not None else None,
        gender=sanitize_string(str(data.get("gender", "") or "")).title() or None,
        phone=phone or None,
        email=normalize_email(data.get("email")) if data.get("email") else None,
        address=sanitize_string(str(data.get("address", "") or ""), max_length=500, allow_newlines=True) or None,
        doctor_id=doctor_id,
        created_by=user.id if user else None,
    )
    db.session.add(patient)
    db.session.commit()
    record_action(user.id, user.role, "patient_registered", target_type="patient",
                  target_id=patient.patient_id, details=f"Patient {patient.name} registered")
    return json_response(201, {"code": "OK", "message": f"Patient {patient.patient_id} created.",
                               "data": patient.to_dict()})


@bp.route("/<int:patient_id>", methods=["PUT"])
@auth_required(DOCTOR_ROLES + STAFF_ROLES)
def update_patient(patient_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    patient = Patient.query.get(patient_id)
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")
    data = require_json()
    errors = _validate_patient_form(data)
    if errors:
        return error_response(400, "Invalid patient data.", "VALIDATION_ERROR", {"errors": errors})

    patient.name = sanitize_string(str(data.get("name", patient.name)))
    if data.get("age") is not None:
        patient.age = int(data["age"])
    if data.get("gender"):
        patient.gender = sanitize_string(str(data["gender"])).title()
    if data.get("phone") is not None:
        patient.phone = sanitize_string(str(data["phone"])) or None
    if data.get("email") is not None:
        patient.email = normalize_email(data["email"]) if data["email"] else None
    if data.get("address") is not None:
        patient.address = sanitize_string(str(data["address"]), max_length=500, allow_newlines=True) or None
    if data.get("doctorId") is not None:
        patient.doctor_id = int(data["doctorId"])
    db.session.commit()
    record_action(user.id, user.role, "patient_updated", target_type="patient",
                  target_id=patient.patient_id, details="Patient record updated")
    return json_response(200, {"code": "OK", "message": "Patient updated.", "data": patient.to_dict()})


@bp.route("/<int:patient_id>", methods=["DELETE"])
@auth_required(["admin"])
def delete_patient(patient_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    patient = Patient.query.get(patient_id)
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")
    pid = patient.patient_id
    # Refuse to delete if patient has screenings (audit safety)
    if Screening.query.filter_by(patient_id=patient.id).first():
        return error_response(409, "Patient has screening records and cannot be deleted.", "CONFLICT")
    db.session.delete(patient)
    db.session.commit()
    record_action(user.id, user.role, "patient_deleted", target_type="patient", target_id=pid)
    return json_response(200, {"code": "OK", "message": f"Patient {pid} deleted."})


@bp.route("/<int:patient_id>/screenings", methods=["GET"])
@auth_required()
def patient_screenings(patient_id):
    from app.api.errors import get_current_user
    user = get_current_user()
    patient = Patient.query.get(patient_id)
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")
    if user and user.role == RoleEnum.DOCTOR.value and patient.doctor_id != user.id:
        return error_response(403, "You can only view patients assigned to you.", "FORBIDDEN")
    q = Screening.query.filter_by(patient_id=patient.id).order_by(Screening.screening_date.desc())
    result = {
        "items": [s.to_dict() for s in q.all()],
        "patientId": patient.id,
        "patientName": patient.name,
    }
    return json_response(200, {"code": "OK", "data": result})


@bp.route("/<int:patient_id>/history", methods=["GET"])
@auth_required()
def patient_history(patient_id):
    """Advanced screening history for one patient.

    Returns every screening ever recorded for the patient, a chronological
    progression timeline and the historical PDF reports. Access follows the
    same rules as the rest of the patient API: a doctor may only open the
    history of a patient assigned to them.
    """
    from app.api.errors import get_current_user
    from app.services.history_service import build_patient_history
    user = get_current_user()
    patient = Patient.query.get(patient_id)
    if not patient:
        return error_response(404, "Patient not found.", "NOT_FOUND")
    if user and user.role == RoleEnum.DOCTOR.value and patient.doctor_id != user.id:
        return error_response(403, "You can only view patients assigned to you.", "FORBIDDEN")
    return json_response(200, {"code": "OK", "data": build_patient_history(patient)})
