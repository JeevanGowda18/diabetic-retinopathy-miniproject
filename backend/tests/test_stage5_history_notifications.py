"""Stage 5 — advanced screening history + screening notifications.

Run:  python -m pytest tests/test_stage5_history_notifications.py -v

Every record created here is clearly labelled ("STAGE5 TEST …") and lives in
the throwaway database prepared by ``tests/conftest.py``. The development
database is never touched and no fake notification is ever inserted by hand —
notifications are only produced by real screening / doctor-review events.

Screening history
-----------------
  1.  test_history_lists_every_screening_of_the_patient
  2.  test_history_timeline_is_chronological
  3.  test_history_shows_no_doctor_details_before_review
  4.  test_history_shows_doctor_verification_after_review
  5.  test_history_provides_image_comparison_data
  6.  test_history_lists_historical_pdf_reports
  7.  test_history_requires_authentication
  8.  test_doctor_cannot_read_another_doctors_patient_history
  9.  test_history_reads_records_without_creating_any
  10. test_history_persists_after_restart

Notifications
-------------
  11. test_notification_created_when_screening_completed
  12. test_notification_created_when_screening_pending_doctor_review
  13. test_notification_created_when_doctor_approves
  14. test_notification_created_when_screening_is_flagged
  15. test_notifications_are_not_duplicated
  16. test_notification_can_be_marked_read
  17. test_mark_all_notifications_as_read
  18. test_notification_links_to_the_relevant_screening
  19. test_notifications_are_scoped_to_their_audience
  20. test_no_notifications_exist_without_a_real_event
  21. test_notifications_persist_after_restart
"""
import io
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402
from app.db import db  # noqa: E402
from app.models import (  # noqa: E402
    DoctorReview, GuidanceRecord, Notification, NotificationRead, Patient,
    Prediction, Report, Screening, TreatmentGuidance, User,
)
from app.utils.security import hash_password  # noqa: E402

TEST_PASSWORD = "Stage5-Test-Pw-2026"
DOCTOR_EMAIL = "stage5.test.doctor@clinic.org"
DOCTOR2_EMAIL = "stage5.test.doctor2@clinic.org"
STAFF_EMAIL = "stage5.test.staff@clinic.org"
ADMIN_EMAIL = "stage5.test.admin@clinic.org"

_DOCTOR_ID = None


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def app():
    application = create_app(config_name="development")
    application.config["TESTING"] = True
    application.config["MAIL_PASSWORD"] = ""
    return application


@pytest.fixture(scope="session")
def stage5_users(app):
    """Create the clearly-labelled Stage 5 test accounts (hashed once)."""
    global _DOCTOR_ID
    with app.app_context():
        accounts = [
            ("STAGE5 TEST Doctor", DOCTOR_EMAIL, "doctor"),
            ("STAGE5 TEST Doctor Two", DOCTOR2_EMAIL, "doctor"),
            ("STAGE5 TEST Staff Operator", STAFF_EMAIL, "staff"),
            ("STAGE5 TEST Admin", ADMIN_EMAIL, "admin"),
        ]
        ids = {}
        for name, email, role in accounts:
            user = User.query.filter_by(email=email).first()
            if user is None:
                user = User(name=name, email=email, role=role,
                            password_hash=hash_password(TEST_PASSWORD), is_active=True)
                db.session.add(user)
                db.session.commit()
            else:
                user.name = name
                user.role = role
                user.is_active = True
                db.session.commit()
            ids[email] = user.id
        _DOCTOR_ID = ids[DOCTOR_EMAIL]
        return ids


@pytest.fixture(scope="session")
def tokens(app, stage5_users):
    """Log in once per role and reuse the tokens for the whole session."""
    tokens = {}
    with app.test_client() as c:
        for email, key in ((DOCTOR_EMAIL, "doctor"),
                           (DOCTOR2_EMAIL, "doctor2"),
                           (STAFF_EMAIL, "staff"),
                           (ADMIN_EMAIL, "admin")):
            r = c.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
            assert r.status_code == 200, r.data
            tokens[key] = r.json["data"]["token"]
    return tokens


@pytest.fixture()
def client(app):
    """A fresh client with a clean database (the test accounts are kept)."""
    with app.app_context():
        for model in (NotificationRead, Notification, GuidanceRecord,
                      TreatmentGuidance, DoctorReview, Report, Prediction,
                      Screening, Patient):
            model.query.delete()
        db.session.commit()
    with app.test_client() as c:
        yield c
    with app.app_context():
        for model in (NotificationRead, Notification, GuidanceRecord,
                      TreatmentGuidance, DoctorReview, Report, Prediction,
                      Screening, Patient):
            model.query.delete()
        db.session.commit()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, email):
    """Log in a single account (used by the restart tests)."""
    r = client.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert r.status_code == 200, r.data
    return r.json["data"]["token"]


def create_patient(client, token, name="STAGE5 TEST Patient",
                   email="stage5.test.patient@clinic.org", doctor_id=None):
    payload = {"name": name, "email": email, "phone": "9876500011", "age": 57}
    payload["doctorId"] = doctor_id if doctor_id is not None else _DOCTOR_ID
    r = client.post("/api/patients", json=payload, headers=auth(token))
    assert r.status_code == 201, r.data
    return r.json["data"]


def upload_image(client, token, patient_id):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (320, 320), (110, 140, 190)).save(buf, format="PNG")
    r = client.post("/api/screenings/upload",
                    data={"patientId": str(patient_id),
                          "file": (io.BytesIO(buf.getvalue()), "stage5_fundus.png")},
                    headers=auth(token), content_type="multipart/form-data")
    assert r.status_code == 200, r.data
    return r.json["data"]


def create_screening(client, token, patient_id, run_ai=False):
    up = upload_image(client, token, patient_id)
    r = client.post("/api/screenings/start",
                    json={"patientId": patient_id, "imagePath": up["fileName"],
                          "width": up["width"], "height": up["height"], "runAI": run_ai},
                    headers=auth(token))
    assert r.status_code == 201, r.data
    return r.json["data"]


def attach_prediction(app, screening_id, predicted_class=0, confidence=0.9,
                      quality="good", probabilities=None):
    """Attach a deterministic prediction row (throwaway test database only)."""
    with app.app_context():
        screening = Screening.query.get(screening_id)
        assert screening is not None
        probs = probabilities or [1.0, 0.0, 0.0, 0.0, 0.0]
        prediction = Prediction(
            model_version="dr-lightweight-cnn-v1",
            model_arch="dr-lightweight-cnn-v1",
            predicted_class=predicted_class,
            class_label=["No DR", "Mild NPDR", "Moderate NPDR", "Severe NPDR",
                         "Proliferative DR"][predicted_class],
            confidence=confidence,
            probabilities_json=json.dumps(probs),
            image_quality_status=quality,
            quality_score=285.07,
            device="cpu",
            inference_time_ms=142.0,
        )
        db.session.add(prediction)
        db.session.commit()
        screening.prediction_id = prediction.id
        db.session.commit()
        return prediction.id


def backdate_screening(app, screening_id, days_ago: int):
    """Move a screening's date into the past (so a real timeline exists)."""
    with app.app_context():
        screening = Screening.query.get(screening_id)
        assert screening is not None
        screening.screening_date = datetime.now(timezone.utc) - timedelta(days=days_ago)
        db.session.commit()


def notifications_of(client, token):
    r = client.get("/api/notifications", headers=auth(token))
    assert r.status_code == 200, r.data
    return r.json["data"]


# ---------------------------------------------------------------------------
# 1. History lists every screening of the patient
# ---------------------------------------------------------------------------

def test_history_lists_every_screening_of_the_patient(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s1 = create_screening(client, tokens["staff"], p["id"])
    s2 = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s1["id"], predicted_class=1, confidence=0.81)
    attach_prediction(app, s2["id"], predicted_class=2, confidence=0.64)

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    data = r.json["data"]

    assert data["patient"]["patientId"] == p["patientId"]
    assert data["summary"]["totalScreenings"] == 2
    ids = {e["screeningId"] for e in data["screenings"]}
    assert ids == {s1["screeningId"], s2["screeningId"]}

    # The AI block carries the model output ...
    entry = next(e for e in data["screenings"] if e["screeningId"] == s1["screeningId"])
    assert entry["ai"]["classLabel"] == "Mild NPDR"
    assert round(entry["ai"]["confidence"], 2) == 0.81
    assert entry["ai"]["imageQualityStatus"] == "good"
    # ... and the doctor block is separate and empty until a doctor acts.
    assert entry["verification"]["verified"] is False
    assert entry["verification"]["doctorName"] is None
    assert "ai" in entry and "verification" in entry


# ---------------------------------------------------------------------------
# 2. The timeline is chronological
# ---------------------------------------------------------------------------

def test_history_timeline_is_chronological(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    older = create_screening(client, tokens["staff"], p["id"])
    newer = create_screening(client, tokens["staff"], p["id"])
    backdate_screening(app, older["id"], days_ago=120)
    backdate_screening(app, newer["id"], days_ago=10)

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    timeline = r.json["data"]["timeline"]
    assert len(timeline) == 2
    dates = [e["screeningDate"] for e in timeline]
    assert dates == sorted(dates), "timeline must run oldest -> newest"
    assert timeline[0]["screeningId"] == older["screeningId"]
    assert timeline[-1]["screeningId"] == newer["screeningId"]


# ---------------------------------------------------------------------------
# 3. No doctor details before a review happened
# ---------------------------------------------------------------------------

def test_history_shows_no_doctor_details_before_review(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.95)

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
    entry = r.json["data"]["screenings"][0]
    v = entry["verification"]
    assert v["reviewStatus"] == "pending"
    assert v["verified"] is False
    assert v["verifiedGrade"] is None
    assert v["verifiedGradeLabel"] is None
    assert v["doctorName"] is None
    assert v["reviewedAt"] is None
    assert v["observations"] is None
    assert v["reviewNotes"] is None
    assert v["clinicalAssessment"] is None
    assert v["guidanceApproved"] is False


# ---------------------------------------------------------------------------
# 4. Doctor verification appears once it is really recorded
# ---------------------------------------------------------------------------

def test_history_shows_doctor_verification_after_review(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=2, confidence=0.71)

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "modified", "doctorGrade": 3,
                          "clinicalAssessment": "Severe NPDR on clinical review.",
                          "observations": "Extensive haemorrhages."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    v = r.json["data"]["screenings"][0]["verification"]
    assert v["reviewStatus"] == "modified"
    assert v["verified"] is True
    assert v["verifiedGrade"] == 3
    assert v["verifiedGradeLabel"] == "Severe NPDR"
    assert v["doctorName"] == "STAGE5 TEST Doctor"
    assert v["clinicalAssessment"] == "Severe NPDR on clinical review."
    assert v["observations"] == "Extensive haemorrhages."
    assert v["reviewedAt"] is not None

    # The AI result is still reported separately and unchanged.
    ai = r.json["data"]["screenings"][0]["ai"]
    assert ai["classLabel"] == "Moderate NPDR"


# ---------------------------------------------------------------------------
# 5. Image comparison data
# ---------------------------------------------------------------------------

def test_history_provides_image_comparison_data(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s1 = create_screening(client, tokens["staff"], p["id"])
    s2 = create_screening(client, tokens["staff"], p["id"])
    backdate_screening(app, s1["id"], days_ago=60)

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    timeline = r.json["data"]["timeline"]
    assert len(timeline) == 2
    for entry in timeline:
        assert entry["image"]["url"], "each history entry must expose its image"
        assert entry["image"]["filename"]
    # The two entries are different screenings, so they can be compared.
    assert timeline[0]["id"] != timeline[1]["id"]

    # The image itself is protected but readable with a valid token.
    img = client.get(timeline[0]["image"]["url"], headers=auth(tokens["staff"]))
    assert img.status_code == 200
    assert len(img.data) > 0


# ---------------------------------------------------------------------------
# 6. Historical PDF reports
# ---------------------------------------------------------------------------

def test_history_lists_historical_pdf_reports(client, tokens, app):
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available")
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.93)

    r = client.post("/api/reports/generate", json={"screeningId": s["id"]},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 201, r.data
    report_id = r.json["data"]["id"]

    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    entry = r.json["data"]["screenings"][0]
    assert len(entry["reports"]) == 1
    report = entry["reports"][0]
    assert report["id"] == report_id
    assert report["previewUrl"].endswith("/preview")
    assert report["downloadUrl"].endswith("/download")

    # Both the preview and the download are authenticated.
    assert client.get(report["previewUrl"], headers=auth(tokens["staff"])).status_code == 200
    assert client.get(report["downloadUrl"], headers=auth(tokens["staff"])).status_code == 200
    assert client.get(report["previewUrl"]).status_code == 401


# ---------------------------------------------------------------------------
# 7. Authentication is required
# ---------------------------------------------------------------------------

def test_history_requires_authentication(client, tokens):
    p = create_patient(client, tokens["staff"])
    assert client.get(f"/api/patients/{p['id']}/history").status_code == 401
    assert client.get("/api/notifications").status_code == 401


# ---------------------------------------------------------------------------
# 8. Doctors are scoped to their own patients
# ---------------------------------------------------------------------------

def test_doctor_cannot_read_another_doctors_patient_history(client, tokens, stage5_users):
    p = create_patient(client, tokens["staff"], doctor_id=stage5_users[DOCTOR_EMAIL])
    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["doctor2"]))
    assert r.status_code == 403
    assert r.json["code"] == "FORBIDDEN"

    # The assigned doctor can read it.
    r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["doctor"]))
    assert r.status_code == 200


# ---------------------------------------------------------------------------
# 9. The history endpoint only reads — it never creates records
# ---------------------------------------------------------------------------

def test_history_reads_records_without_creating_any(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=1, confidence=0.88)

    with app.app_context():
        before = {
            "patients": Patient.query.count(),
            "screenings": Screening.query.count(),
            "predictions": Prediction.query.count(),
            "reviews": DoctorReview.query.count(),
            "reports": Report.query.count(),
            "notifications": Notification.query.count(),
        }

    for _ in range(3):
        r = client.get(f"/api/patients/{p['id']}/history", headers=auth(tokens["staff"]))
        assert r.status_code == 200

    with app.app_context():
        after = {
            "patients": Patient.query.count(),
            "screenings": Screening.query.count(),
            "predictions": Prediction.query.count(),
            "reviews": DoctorReview.query.count(),
            "reports": Report.query.count(),
            "notifications": Notification.query.count(),
        }
    assert before == after


# ---------------------------------------------------------------------------
# 10. History survives an application restart
# ---------------------------------------------------------------------------

def test_history_persists_after_restart(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    restarted = create_app(config_name="development")
    restarted.config["TESTING"] = True
    with restarted.test_client() as c2:
        tok = login(c2, STAFF_EMAIL)
        r = c2.get(f"/api/patients/{p['id']}/history", headers=auth(tok))
        assert r.status_code == 200, r.data
        data = r.json["data"]
        assert data["summary"]["totalScreenings"] == 1
        assert data["screenings"][0]["screeningId"] == s["screeningId"]


# ---------------------------------------------------------------------------
# 11. A completed screening raises a notification
# ---------------------------------------------------------------------------

def test_notification_created_when_screening_completed(client, tokens, app):
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available")
    p = create_patient(client, tokens["staff"])
    up = upload_image(client, tokens["staff"], p["id"])

    # The real pipeline runs so the notification is produced by a real event.
    r = client.post("/api/screenings/start",
                    json={"patientId": p["id"], "imagePath": up["fileName"],
                          "width": up["width"], "height": up["height"], "runAI": True},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 201, r.data
    screening_id = r.json["data"]["id"]

    data = notifications_of(client, tokens["admin"])
    assert data["unreadCount"] >= 1
    completed = [n for n in data["items"] if n["type"] == "screening_completed"]
    assert completed, "a completed screening must raise a notification"
    assert completed[0]["screeningId"] == screening_id
    assert completed[0]["title"]
    assert completed[0]["description"]
    assert completed[0]["createdAt"]
    assert completed[0]["isRead"] is False


# ---------------------------------------------------------------------------
# 12. A screening waiting for verification raises a notification
# ---------------------------------------------------------------------------

def test_notification_created_when_screening_pending_doctor_review(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    # The pending-doctor-review event is raised by the screening service.
    from app.services.notification_service import notify_pending_doctor_review
    with app.app_context():
        screening = Screening.query.get(s["id"])
        notify_pending_doctor_review(screening, actor=None)

    data = notifications_of(client, tokens["doctor"])
    pending = [n for n in data["items"] if n["type"] == "pending_doctor_review"]
    assert pending, "the assigned doctor must be told the screening is waiting"
    assert pending[0]["screeningId"] == s["id"]
    assert pending[0]["patientCode"] == p["patientId"]
    assert "Pending Doctor Review" in pending[0]["description"] or \
        "pending doctor verification" in pending[0]["description"].lower()


# ---------------------------------------------------------------------------
# 13. A doctor approval raises a notification
# ---------------------------------------------------------------------------

def test_notification_created_when_doctor_approves(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)

    r = client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data

    data = notifications_of(client, tokens["admin"])
    approvals = [n for n in data["items"] if n["type"] == "doctor_approval"]
    assert approvals, "a doctor approval must raise a notification"
    assert approvals[0]["screeningId"] == s["id"]
    assert approvals[0]["actorName"] == "STAGE5 TEST Doctor"
    assert "confirmed" in approvals[0]["description"].lower()


# ---------------------------------------------------------------------------
# 14. A flagged screening raises a notification
# ---------------------------------------------------------------------------

def test_notification_created_when_screening_is_flagged(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=3, confidence=0.7)

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "recapture_required",
                          "recaptureReason": "Image is not gradable."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data

    data = notifications_of(client, tokens["admin"])
    flagged = [n for n in data["items"] if n["type"] == "flagged_for_review"]
    assert flagged, "a flagged screening must raise a notification"
    assert flagged[0]["screeningId"] == s["id"]


# ---------------------------------------------------------------------------
# 15. No duplicate notifications
# ---------------------------------------------------------------------------

def test_notifications_are_not_duplicated(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)

    # Submitting the same decision three times must not duplicate anything.
    for _ in range(3):
        client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                    headers=auth(tokens["doctor"]))

    # The admin sees the approval exactly once.
    admin_data = notifications_of(client, tokens["admin"])
    approvals = [n for n in admin_data["items"] if n["type"] == "doctor_approval"]
    assert len(approvals) == 1, "the same event must not be stored twice for one reader"

    # The staff member who ran the screening sees it exactly once as well.
    staff_data = notifications_of(client, tokens["staff"])
    staff_approvals = [n for n in staff_data["items"] if n["type"] == "doctor_approval"]
    assert len(staff_approvals) == 1

    # In the database the event exists once per audience (admin + the staff
    # member who ran the screening) and never twice for the same audience.
    with app.app_context():
        rows = Notification.query.filter_by(
            type="doctor_approval", screening_id=s["id"]).all()
        assert len(rows) == 2
        keys = [r.dedupe_key for r in rows]
        assert len(set(keys)) == len(keys)
        assert len({(r.target_user_id, r.target_role) for r in rows}) == len(rows)


# ---------------------------------------------------------------------------
# 16. Marking a single notification as read
# ---------------------------------------------------------------------------

def test_notification_can_be_marked_read(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    data = notifications_of(client, tokens["admin"])
    assert data["unreadCount"] >= 1
    notification = data["items"][0]
    assert notification["isRead"] is False

    r = client.post(f"/api/notifications/{notification['id']}/read", json={},
                    headers=auth(tokens["admin"]))
    assert r.status_code == 200, r.data
    assert r.json["data"]["isRead"] is True

    data = notifications_of(client, tokens["admin"])
    assert data["unreadCount"] == data["total"] - sum(1 for i in data["items"] if i["isRead"])
    assert all(i["isRead"] for i in data["items"] if i["id"] == notification["id"])

    # The read state is per reader: the staff member who ran the screening has
    # their own copy of the approval notification and it is still unread.
    other = notifications_of(client, tokens["staff"])
    assert other["items"], "the staff member who ran the screening is an audience too"
    assert all(i["isRead"] is False for i in other["items"])

    # An unrelated doctor sees nothing at all.
    unrelated = notifications_of(client, tokens["doctor2"])
    assert unrelated["items"] == []


# ---------------------------------------------------------------------------
# 17. Mark all as read
# ---------------------------------------------------------------------------

def test_mark_all_notifications_as_read(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s1 = create_screening(client, tokens["staff"], p["id"])
    s2 = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s1["id"], predicted_class=0, confidence=0.9)
    attach_prediction(app, s2["id"], predicted_class=1, confidence=0.8)
    client.post(f"/api/review/{s1['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))
    client.post(f"/api/review/{s2['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    data = notifications_of(client, tokens["admin"])
    assert data["unreadCount"] >= 2

    r = client.post("/api/notifications/read-all", json={}, headers=auth(tokens["admin"]))
    assert r.status_code == 200, r.data
    assert r.json["data"]["marked"] >= 2

    data = notifications_of(client, tokens["admin"])
    assert data["unreadCount"] == 0
    assert all(i["isRead"] for i in data["items"])

    r = client.get("/api/notifications/unread-count", headers=auth(tokens["admin"]))
    assert r.status_code == 200
    assert r.json["data"]["unreadCount"] == 0


# ---------------------------------------------------------------------------
# 18. A notification points at the relevant screening
# ---------------------------------------------------------------------------

def test_notification_links_to_the_relevant_screening(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    data = notifications_of(client, tokens["admin"])
    notification = data["items"][0]
    assert notification["link"] == f"/screenings/{s['id']}"
    assert notification["screeningId"] == s["id"]
    assert notification["screeningCode"] == s["screeningId"]

    # The screening the notification points at really exists.
    r = client.get(f"/api/screenings/{notification['screeningId']}",
                   headers=auth(tokens["admin"]))
    assert r.status_code == 200
    assert r.json["data"]["screeningId"] == s["screeningId"]


# ---------------------------------------------------------------------------
# 19. Notifications are scoped to their audience
# ---------------------------------------------------------------------------

def test_notifications_are_scoped_to_their_audience(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    # The admin sees the approval notification.
    admin_data = notifications_of(client, tokens["admin"])
    assert any(n["type"] == "doctor_approval" for n in admin_data["items"])

    # The staff member who ran the screening is told about the approval.
    staff_data = notifications_of(client, tokens["staff"])
    assert any(n["type"] == "doctor_approval" for n in staff_data["items"])

    # An unrelated doctor (not assigned to the patient) does not see it.
    other = notifications_of(client, tokens["doctor2"])
    assert other["items"] == []


# ---------------------------------------------------------------------------
# 20. No notification without a real event
# ---------------------------------------------------------------------------

def test_no_notifications_exist_without_a_real_event(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    create_screening(client, tokens["staff"], p["id"])

    # A screening that was started but has no AI result is not a completed
    # screening, so it must not raise a completion notification.
    data = notifications_of(client, tokens["admin"])
    assert data["items"] == []
    assert data["unreadCount"] == 0

    with app.app_context():
        assert Notification.query.count() == 0


# ---------------------------------------------------------------------------
# 21. Notifications survive an application restart
# ---------------------------------------------------------------------------

def test_notifications_persist_after_restart(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    before = notifications_of(client, tokens["admin"])
    assert before["unreadCount"] >= 1
    target = before["items"][0]
    client.post(f"/api/notifications/{target['id']}/read", json={},
                headers=auth(tokens["admin"]))

    restarted = create_app(config_name="development")
    restarted.config["TESTING"] = True
    with restarted.test_client() as c2:
        tok = login(c2, ADMIN_EMAIL)
        after = notifications_of(c2, tok)
        assert after["total"] == before["total"]
        assert after["unreadCount"] == 0
        assert all(i["isRead"] for i in after["items"])
        assert any(i["screeningId"] == s["id"] for i in after["items"])
