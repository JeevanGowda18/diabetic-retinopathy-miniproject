"""Static file serving for uploads, Grad-CAM images and reports.

Patient data, screened images and generated reports must NOT be publicly
accessible: every route requires authentication.
"""
from flask import Blueprint, send_from_directory

from app.api.errors import auth_required
from app.config import Config

bp = Blueprint("static_views", __name__)

FOLDERS = {
    "uploads": Config.UPLOAD_FOLDER,
    "gradcam": Config.GRADCAM_FOLDER,
    "enhanced": Config.ENHANCED_FOLDER,
    "reports": Config.REPORT_FOLDER,
}


def register_static_routes(app):
    for name, folder in FOLDERS.items():
        app.config[name.upper() + "_FOLDER"] = folder
        app.add_url_rule(
            f"/static/{name}/<path:filename>",
            endpoint=f"static_{name}",
            view_func=_make_view(name, folder),
        )


def _make_view(name, folder):
    @auth_required(["admin", "doctor", "staff"])
    def view(filename):
        # Sanitize: never allow traversal above the folder
        from pathlib import PurePosixPath
        p = PurePosixPath(filename)
        if p.is_absolute() or ".." in p.parts:
            return ("", 404)

        # Doctors may only load assets that belong to their own patients.
        from app.api.errors import get_current_user
        user = get_current_user()
        if user and user.role == "doctor":
            from app.models import Report, Screening
            if name == "uploads":
                record = Screening.query.filter_by(image_filename=filename).first()
                patient = record.patient if record else None
            elif name == "gradcam":
                record = Screening.query.filter(Screening.gradcam_path.endswith(filename)).first()
                patient = record.patient if record else None
            elif name == "enhanced":
                record = Screening.query.filter(Screening.enhanced_image_path.endswith(filename)).first()
                patient = record.patient if record else None
            else:  # reports
                record = Report.query.filter_by(file_name=filename).first()
                patient = record.patient if record else None
            if not patient or patient.doctor_id != user.id:
                return ("", 403)

        return send_from_directory(str(folder), filename, as_attachment=False)
    return view
