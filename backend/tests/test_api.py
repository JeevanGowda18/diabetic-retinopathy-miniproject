"""Backend E2E tests for DR Vision AI (Flask test client).

Run:  python -m pytest tests/test_api.py -v
"""
import json
import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

# Tests must never touch the development database or patient files.
# The writable locations are redirected to a throwaway directory in
# tests/conftest.py, which pytest imports before any test module — module level
# code here would run too late to influence app.config.
from app import create_app  # noqa: E402
from app.db import db  # noqa: E402
from app.models import Patient, Report, Screening, User  # noqa: E402
from app.utils.security import hash_password, generate_id  # noqa: E402


@pytest.fixture(scope="session")
def app():
    app = create_app(config_name="development")
    app.config["TESTING"] = True
    app.config["MAIL_PASSWORD"] = ""  # email is not configured; must be handled
    return app


@pytest.fixture()
def client(app):
    # clean stale data before each test
    with app.app_context():
        from app.models import DoctorReview, EmailLog, Prediction
        for model in (Screening, Report, DoctorReview, Prediction, EmailLog, Patient):
            model.query.delete()
        db.session.commit()
    with app.test_client() as c:
        yield c
    # cleanup between tests — keep seeded users (admin/staff), clean transactional data
    with app.app_context():
        for model in (Screening, Report, DoctorReview, Prediction, EmailLog, Patient):
            model.query.delete()
        db.session.commit()


@pytest.fixture()
def admin_token(app, client):
    from app.config import Config
    pw = Config.DEFAULT_STAFF_PASSWORD or "changeme123"
    with app.app_context():
        user = User.query.filter_by(role="admin").first()
        if not user:
            user = User(name="Admin", email="admin@drvisionai.local", role="admin",
                        password_hash=hash_password(pw), is_active=True)
            db.session.add(user)
            db.session.commit()
    resp = client.post("/api/auth/login", json={"email": "admin@drvisionai.local", "password": pw})
    assert resp.status_code == 200, resp.data
    return resp.json["data"]["token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def create_patient(client, token, name="Test Patient", email="p@example.com", phone="9876543210"):
    r = client.post("/api/patients", json={"name": name, "email": email, "phone": phone, "age": 45},
                    headers=auth(token))
    assert r.status_code == 201, r.data
    return r.json["data"]


def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json["status"] == "ok"


def test_admin_login(admin_token):
    assert isinstance(admin_token, str) and admin_token


def test_auth_requires_login(client):
    r = client.get("/api/patients")
    assert r.status_code == 401
    assert r.json["code"] == "UNAUTHORIZED"


def test_patient_crud(client, admin_token):
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    assert p["patientId"].startswith("DRV-P")

    # Duplicate prevention
    dup = client.post("/api/patients", json={"name": p["name"], "phone": p["phone"]},
                      headers=tok)
    assert dup.status_code == 400

    # Get + list
    assert client.get(f"/api/patients/{p['id']}", headers=tok).status_code == 200
    lst = client.get("/api/patients?search=Test", headers=tok)
    assert lst.status_code == 200 and lst.json["data"]["items"]

    # Update
    r = client.put(f"/api/patients/{p['id']}", json={"age": 50, "name": p["name"]}, headers=tok)
    assert r.status_code == 200


def test_upload_image(client, admin_token):
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    # Create a tiny valid PNG with PIL
    import io
    from PIL import Image
    buf = io.BytesIO()
    img = Image.new("RGB", (300, 300), (120, 160, 200))
    img.save(buf, format="PNG")
    data = buf.getvalue()
    r = client.post("/api/screenings/upload",
                    data={"patientId": str(p["id"]),
                          "file": (io.BytesIO(data), "fundus_001.png")},
                    headers=tok,
                    content_type="multipart/form-data")
    assert r.status_code == 200, r.data
    d = r.json["data"]
    assert d["imageUrl"].startswith("/static/uploads/")
    assert d["width"] > 0

    # Preview is served with auth (imageUrl is already /static/uploads/...)
    r2 = client.get(d["imageUrl"], headers=tok)
    assert r2.status_code == 200


def test_invalid_upload_extension(client, admin_token):
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    r = client.post("/api/screenings/upload",
                    data={"patientId": str(p["id"]), "file": (b"not an image", "evil.exe")},
                    headers=tok, content_type="multipart/form-data")
    assert r.status_code == 400


def test_screening_start_and_prediction(client, admin_token):
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available — run training first")
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (90, 130, 180)).save(buf, format="PNG")
    r = client.post("/api/screenings/upload",
                    data={"patientId": str(p["id"]), "file": (io.BytesIO(buf.getvalue()), "fundus.png")},
                    headers=tok, content_type="multipart/form-data")
    assert r.status_code == 200
    d = r.json["data"]

    r = client.post("/api/screenings/start", json={"patientId": p["id"], "imagePath": d["fileName"],
                                                   "width": d["width"], "height": d["height"],
                                                   "runAI": True},
                    headers=tok)
    assert r.status_code == 201, r.data
    sd = r.json["data"]
    pred = sd.get("prediction") or client.get(f"/api/screenings/{sd['id']}/prediction",
                                              headers=tok).json["data"]
    assert pred["predictedClass"] in range(5)
    assert len(pred["probabilities"]) == 5
    assert abs(sum(pred["probabilities"]) - 1.0) < 0.05


def upload_image(client, token, patient_id, w=300, h=300):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (90, 130, 180)).save(buf, format="PNG")
    r = client.post("/api/screenings/upload",
                    data={"patientId": str(patient_id),
                          "file": (io.BytesIO(buf.getvalue()), "fundus.png")},
                    headers=auth(token), content_type="multipart/form-data")
    assert r.status_code == 200, r.data
    return r.json["data"]


def test_doctor_review(client, admin_token):
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    up = upload_image(client, admin_token, p["id"])
    r = client.post("/api/screenings/start",
                    json={"patientId": p["id"], "imagePath": up["fileName"], "runAI": False},
                    headers=tok)
    assert r.status_code == 201, r.data
    sid = r.json["data"]["id"]
    r = client.post(f"/api/screenings/{sid}/review", json={"status": "confirmed",
                                                           "observations": "ok", "referralInitiated": False},
                    headers=tok)
    assert r.status_code == 200, r.data


def test_report_generation(client, admin_token):
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available")
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), (50, 90, 130)).save(buf, format="PNG")
    client.post("/api/screenings/upload",
                data={"patientId": str(p["id"]), "file": (io.BytesIO(buf.getvalue()), "fundus.png")},
                headers=tok, content_type="multipart/form-data")
    r = client.post("/api/screenings/start", json={"patientId": p["id"], "runAI": True}, headers=tok)
    assert r.status_code == 201
    sid = r.json["data"]["id"]
    r = client.post("/api/reports/generate", json={"screeningId": sid}, headers=tok)
    assert r.status_code == 201, r.data
    rep_id = r.json["data"]["reportId"]
    assert rep_id.startswith("DRV-R")

    # PDF exists on disk
    from app.models import Report
    rep = Report.query.filter_by(report_id=rep_id).first()
    assert rep and Path(rep.file_path).exists()

    # Download
    dl = client.get(f"/api/reports/{rep.id}/download", headers=tok)
    assert dl.status_code == 200


def test_email_config_error_when_not_configured(client, admin_token):
    """If SMTP is not configured, sending must fail honestly (not pretend to send)."""
    from app.config import Config
    if Config.MAIL_USERNAME and Config.MAIL_PASSWORD:
        pytest.skip("SMTP is configured in this environment")
    tok = auth(admin_token)
    p = create_patient(client, admin_token)
    up = upload_image(client, admin_token, p["id"])
    r = client.post("/api/screenings/start",
                    json={"patientId": p["id"], "imagePath": up["fileName"], "runAI": False},
                    headers=tok)
    assert r.status_code == 201, r.data
    # Directly check the email service behavior
    from app.services.email_service import check_mail_configured, send_screening_report_email
    ok, err = check_mail_configured()
    assert ok is False  # nothing configured in test env
    result = send_screening_report_email("someone@example.com", "DRV-S0001", "DRV-R0001",
                                         "Pat", "2026-01-01", "/nonexistent.pdf")
    assert result["status"] in ("failed", "not_configured")


def test_admin_dashboard(client, admin_token):
    r = client.get("/api/admin/dashboard", headers=auth(admin_token))
    assert r.status_code == 200
    assert "totals" in r.json["data"]


def test_logout(client, admin_token):
    r = client.post("/api/auth/logout", headers=auth(admin_token))
    assert r.status_code == 200
