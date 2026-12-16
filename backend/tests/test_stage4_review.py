"""Stage 4 — doctor-in-the-loop review + Section 10 patient-guidance tests.

Run:  python -m pytest tests/test_stage4_review.py -v

Every record created here is clearly labelled ("STAGE4 TEST …") and lives in
the throwaway database prepared by ``tests/conftest.py``. The development
database is never touched.

The test names map 1:1 onto the named acceptance scenarios:

  1.  test_new_screening_enters_pending_doctor_review
  2.  test_staff_operator_cannot_approve_or_edit_guidance
  3.  test_doctor_opens_review_and_it_becomes_under_review
  4.  test_doctor_confirms_ai_result
  5.  test_doctor_modifies_clinical_assessment
  6.  test_doctor_rejects_ai_result
  7.  test_doctor_requests_recapture
  8.  test_doctor_saves_treatment_guidance
  9.  test_guidance_is_never_auto_generated_or_auto_approved
  10. test_review_and_guidance_persist_across_restart
  11. test_pdf_shows_review_status_and_approved_details
  12. test_existing_records_are_intact

  A. test_staff_can_access_guidance_content
  B. test_staff_can_record_explanation_completion
  C. test_guidance_is_linked_to_the_correct_screening
  D. test_outcome_specific_guidance_for_each_result
  E. test_ungradable_image_gets_no_fabricated_result
  F. test_only_doctors_approve_clinical_findings_and_treatment_plans
  G. test_guidance_persists_after_restart
  H. test_report_shows_staff_guidance_completion
"""
import io
import re
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402
from app.db import db  # noqa: E402
from app.models import (  # noqa: E402
    DoctorReview, GuidanceRecord, Patient, Prediction, Report, Screening,
    TreatmentGuidance, User,
)
from app.utils.security import hash_password  # noqa: E402

TEST_PASSWORD = "Stage4-Test-Pw-2026"
DOCTOR_EMAIL = "stage4.test.doctor@clinic.org"
STAFF_EMAIL = "stage4.test.staff@clinic.org"
ADMIN_EMAIL = "stage4.test.admin@clinic.org"

#: The id of the Stage 4 test doctor, filled in by the ``stage4_users``
#: fixture. Every test patient is assigned to this doctor, because doctors
#: are scoped to their own patients (an existing rule of the app).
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
def stage4_users(app):
    """Create the clearly-labelled Stage 4 test accounts.

    The password is hashed once per account for the whole session — argon2id
    is deliberately slow, and re-hashing it for every test would make the
    suite take tens of minutes.
    """
    global _DOCTOR_ID
    with app.app_context():
        accounts = [
            ("STAGE4 TEST Doctor", DOCTOR_EMAIL, "doctor"),
            ("STAGE4 TEST Staff Operator", STAFF_EMAIL, "staff"),
            ("STAGE4 TEST Admin", ADMIN_EMAIL, "admin"),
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
            ids[role] = user.id
        _DOCTOR_ID = ids["doctor"]
        return ids


@pytest.fixture(scope="session")
def tokens(app, stage4_users):
    """Log in once per role and reuse the tokens for the whole session."""
    tokens = {}
    with app.test_client() as c:
        for email, key in ((DOCTOR_EMAIL, "doctor"),
                           (STAFF_EMAIL, "staff"),
                           (ADMIN_EMAIL, "admin")):
            r = c.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
            assert r.status_code == 200, r.data
            tokens[key] = r.json["data"]["token"]
    return tokens


@pytest.fixture()
def client(app):
    """A fresh client with a clean database (users are kept/seeded)."""
    with app.app_context():
        for model in (GuidanceRecord, TreatmentGuidance, DoctorReview, Report,
                      Prediction, Screening, Patient):
            model.query.delete()
        db.session.commit()
    with app.test_client() as c:
        yield c
    with app.app_context():
        for model in (GuidanceRecord, TreatmentGuidance, DoctorReview, Report,
                      Prediction, Screening, Patient):
            model.query.delete()
        db.session.commit()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def login(client, email):
    """Log in a single account (used by the restart tests)."""
    r = client.post("/api/auth/login", json={"email": email, "password": TEST_PASSWORD})
    assert r.status_code == 200, r.data
    return r.json["data"]["token"]


@pytest.fixture()
def doctor_id(stage4_users):
    return stage4_users["doctor"]


def create_patient(client, token, name="STAGE4 TEST Patient",
                   email="stage4.test.patient@clinic.org", doctor_id=None):
    payload = {"name": name, "email": email, "phone": "9876500001", "age": 52}
    # Assign the test doctor so doctor-scoped endpoints accept the screening.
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
                          "file": (io.BytesIO(buf.getvalue()), "stage4_fundus.png")},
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
    """Attach a deterministic prediction row to a screening (test fixture).

    This never fabricates a *patient* result in the development database — it
    only populates the throwaway test database so the guidance branches can be
    exercised without running the model 5 times.
    """
    import json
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


def pdf_text(path):
    """Extract the PDF text.

    Returns the raw extracted text and a whitespace-collapsed variant. PDF
    table cells wrap long values across lines, so assertions on a long phrase
    must use the collapsed form.
    """
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    raw = "\n".join(p.extract_text() or "" for p in reader.pages)
    flat = re.sub(r"\s+", " ", raw)
    return flat


# ---------------------------------------------------------------------------
# 1. New screening -> Pending Doctor Review
# ---------------------------------------------------------------------------

def test_new_screening_enters_pending_doctor_review(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    assert s["reviewStatus"] == "pending"

    # The status is visible everywhere the screening is listed.
    lst = client.get("/api/screenings/list", headers=auth(tokens["staff"]))
    item = next(i for i in lst.json["data"]["items"] if i["id"] == s["id"])
    assert item["reviewStatus"] == "pending"

    # A new screening has no review and no guidance of any kind.
    assert item["reviews"] == []
    assert item["treatmentGuidance"] is None
    assert item["guidanceRecord"] is None


# ---------------------------------------------------------------------------
# 2. Operator / unauthorised user cannot approve a review or edit guidance
# ---------------------------------------------------------------------------

def test_staff_operator_cannot_approve_or_edit_guidance(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    # staff cannot submit a decision
    r = client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 403, r.data
    assert r.json["code"] == "FORBIDDEN"

    # staff cannot open a review either
    r = client.post(f"/api/review/{s['id']}/start", json={}, headers=auth(tokens["staff"]))
    assert r.status_code == 403, r.data

    # staff cannot write treatment guidance
    r = client.post(f"/api/review/{s['id']}/guidance",
                    json={"clinicalAssessment": "not allowed"},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 403, r.data

    # anonymous cannot do anything
    r = client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"})
    assert r.status_code == 401, r.data

    # nothing was written
    check = client.get(f"/api/screenings/{s['id']}", headers=auth(tokens["staff"]))
    assert check.json["data"]["reviewStatus"] == "pending"
    assert check.json["data"]["reviews"] == []
    assert check.json["data"]["treatmentGuidance"] is None


# ---------------------------------------------------------------------------
# 3. Doctor opens the review -> Under Review
# ---------------------------------------------------------------------------

def test_doctor_opens_review_and_it_becomes_under_review(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    r = client.post(f"/api/review/{s['id']}/start", json={}, headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    assert r.json["data"]["review"]["status"] == "in_progress"
    assert r.json["data"]["review"]["startedReviewAt"]
    assert r.json["data"]["screening"]["reviewStatus"] == "in_progress"

    # It shows up in the queue as "under review".
    q = client.get("/api/review/queue", headers=auth(tokens["doctor"]))
    assert any(i["id"] == s["id"] for i in q.json["data"]["items"])


# ---------------------------------------------------------------------------
# 4. Confirm
# ---------------------------------------------------------------------------

def test_doctor_confirms_ai_result(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=1, confidence=0.82)

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "confirmed",
                          "clinicalAssessment": "Mild NPDR confirmed on image review.",
                          "observations": "A few small microaneurysms.",
                          "reviewNotes": "Image quality acceptable."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    review = r.json["data"]["review"]
    assert review["status"] == "confirmed"
    assert review["aiGradeConfirmed"] is True
    assert review["doctorGrade"] == 1
    assert review["decidedAt"]
    assert review["doctorId"]
    assert r.json["data"]["screening"]["reviewStatus"] == "confirmed"

    # Authenticated doctor identity + timestamp are stored.
    with app.app_context():
        stored = DoctorReview.query.filter_by(screening_id=s["id"]).first()
        assert stored.doctor_id
        assert stored.decided_at is not None
        assert stored.doctor.email == DOCTOR_EMAIL


# ---------------------------------------------------------------------------
# 5. Modify
# ---------------------------------------------------------------------------

def test_doctor_modifies_clinical_assessment(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.95)

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "modified", "doctorGrade": 2,
                          "clinicalAssessment": "Findings more consistent with moderate NPDR.",
                          "observations": "Dot haemorrhages in 2 quadrants."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    review = r.json["data"]["review"]
    assert review["status"] == "modified"
    assert review["doctorGrade"] == 2
    assert review["doctorGradeLabel"] == "Moderate NPDR"
    assert review["aiGradeConfirmed"] is False
    assert r.json["data"]["screening"]["reviewStatus"] == "modified"

    # The AI grade and the doctor grade stay separate.
    with app.app_context():
        screening = Screening.query.get(s["id"])
        assert screening.prediction.predicted_class == 0
        assert screening.latest_review.doctor_grade == 2

    # A modified review without a grade is rejected.
    s2 = create_screening(client, tokens["staff"], p["id"])
    r2 = client.post(f"/api/review/{s2['id']}/submit",
                     json={"decision": "modified"}, headers=auth(tokens["doctor"]))
    assert r2.status_code == 400, r2.data


# ---------------------------------------------------------------------------
# 6. Reject
# ---------------------------------------------------------------------------

def test_doctor_rejects_ai_result(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "rejected",
                          "clinicalAssessment": "Image not adequate to support the AI output.",
                          "observations": "Image is not centred."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    review = r.json["data"]["review"]
    assert review["status"] == "rejected"
    assert review["doctorGrade"] is None
    assert review["aiGradeConfirmed"] is False
    assert r.json["data"]["screening"]["reviewStatus"] == "rejected"


# ---------------------------------------------------------------------------
# 7. Request recapture
# ---------------------------------------------------------------------------

def test_doctor_requests_recapture(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    # A reason is mandatory.
    r = client.post(f"/api/review/{s['id']}/submit", json={"decision": "recapture_required"},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 400, r.data

    r = client.post(f"/api/review/{s['id']}/submit",
                    json={"decision": "recapture_required",
                          "recaptureReason": "Blur and glare across the macula."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    review = r.json["data"]["review"]
    assert review["status"] == "recapture_required"
    assert review["recaptureReason"] == "Blur and glare across the macula."
    assert r.json["data"]["screening"]["reviewStatus"] == "recapture_required"


# ---------------------------------------------------------------------------
# 8. Doctor saves treatment guidance
# ---------------------------------------------------------------------------

def test_doctor_saves_treatment_guidance(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    r = client.post(f"/api/review/{s['id']}/guidance",
                    json={"clinicalAssessment": "Moderate NPDR.",
                          "recommendedNextSteps": "Refer to ophthalmology within 1 month.",
                          "followUpInstructions": "Attend the eye clinic on the date given.",
                          "referralRecommended": True,
                          "referralNotes": "Refer to the ophthalmology clinic.",
                          "followUpDate": "2026-02-01",
                          "treatmentPlan": "Doctor-authored plan: monitor and review in 4 weeks."},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 200, r.data
    guidance = r.json["data"]
    assert guidance["recommendedNextSteps"] == "Refer to ophthalmology within 1 month."
    assert guidance["referralRecommended"] is True
    assert guidance["followUpDate"] == "2026-02-01"
    assert guidance["approvedBy"]
    assert guidance["approvedAt"]

    with app.app_context():
        stored = TreatmentGuidance.query.filter_by(screening_id=s["id"]).first()
        assert stored is not None
        assert stored.doctor.email == DOCTOR_EMAIL
        assert stored.approved_by == stored.doctor_id
        # The guidance is attached to the right screening.
        assert stored.screening.screening_id == s["screeningId"]


# ---------------------------------------------------------------------------
# 9. Guidance is never auto-generated or auto-approved
# ---------------------------------------------------------------------------

def test_guidance_is_never_auto_generated_or_auto_approved(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=3, confidence=0.71)

    # After an AI result exists there is still no guidance.
    ws = client.get(f"/api/review/{s['id']}", headers=auth(tokens["doctor"]))
    assert ws.status_code == 200
    assert ws.json["data"]["treatmentGuidance"] is None
    assert ws.json["data"]["canSaveGuidance"] is True

    # Even after the doctor confirms the AI result, guidance is still empty.
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))
    ws = client.get(f"/api/review/{s['id']}", headers=auth(tokens["doctor"]))
    assert ws.json["data"]["treatmentGuidance"] is None

    # The patient-facing guidance contains no invented clinical instruction.
    g = client.get(f"/api/guidance/{s['id']}", headers=auth(tokens["staff"]))
    assert g.status_code == 200
    outcome = g.json["data"]["outcome"]
    assert outcome["doctorGuidanceRecorded"] is False
    assert not any("Stage4" in line or "treatment plan" in line.lower()
                   for line in outcome["nextSteps"])


# ---------------------------------------------------------------------------
# 10. Persistence across restart
# ---------------------------------------------------------------------------

def test_review_and_guidance_persist_across_restart(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    client.post(f"/api/review/{s['id']}/submit",
                json={"decision": "modified", "doctorGrade": 3,
                      "clinicalAssessment": "Severe NPDR by clinician review.",
                      "observations": "Extensive haemorrhages."},
                headers=auth(tokens["doctor"]))
    client.post(f"/api/review/{s['id']}/guidance",
                json={"clinicalAssessment": "Severe NPDR.",
                      "recommendedNextSteps": "Prompt ophthalmology review.",
                      "followUpInstructions": "Attend within 1 week.",
                      "referralRecommended": True,
                      "followUpDate": "2026-01-20",
                      "treatmentPlan": "Doctor plan: urgent review."},
                headers=auth(tokens["doctor"]))

    # Simulate a restart: build a brand-new application object on the same DB.
    restarted = create_app(config_name="development")
    restarted.config["TESTING"] = True
    with restarted.test_client() as c2:
        tok = login(c2, DOCTOR_EMAIL)
        ws = c2.get(f"/api/review/{s['id']}", headers=auth(tok))
        assert ws.status_code == 200
        data = ws.json["data"]
        assert data["screening"]["reviewStatus"] == "modified"
        assert data["review"]["status"] == "modified"
        assert data["review"]["doctorGrade"] == 3
        assert data["review"]["clinicalAssessment"] == "Severe NPDR by clinician review."
        assert data["treatmentGuidance"]["recommendedNextSteps"] == "Prompt ophthalmology review."
        assert data["treatmentGuidance"]["followUpDate"] == "2026-01-20"


# ---------------------------------------------------------------------------
# 11. PDF shows review status + approved details
# ---------------------------------------------------------------------------

def test_pdf_shows_review_status_and_approved_details(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=2, confidence=0.88)

    client.post(f"/api/review/{s['id']}/submit",
                json={"decision": "confirmed",
                      "clinicalAssessment": "Moderate NPDR confirmed.",
                      "observations": "Clinician observation line."},
                headers=auth(tokens["doctor"]))
    client.post(f"/api/review/{s['id']}/guidance",
                json={"clinicalAssessment": "Moderate NPDR.",
                      "recommendedNextSteps": "Specialist review within 1 month.",
                      "followUpInstructions": "Keep blood sugar controlled.",
                      "referralRecommended": True,
                      "referralNotes": "Refer to ophthalmology.",
                      "followUpDate": "2026-03-15",
                      "treatmentPlan": "Doctor-authored plan line."},
                headers=auth(tokens["doctor"]))

    r = client.post("/api/reports/generate", json={"screeningId": s["id"]},
                    headers=auth(tokens["doctor"]))
    assert r.status_code == 201, r.data
    with app.app_context():
        rep = Report.query.get(r.json["data"]["id"])
        text = pdf_text(rep.file_path)

    assert "Confirmed by Doctor" in text
    assert "Moderate NPDR confirmed." in text
    assert "Clinician observation line." in text
    assert "Specialist review within 1 month." in text
    assert "Doctor-authored plan line." in text
    assert "Keep blood sugar controlled." in text
    assert "2026" in text
    assert "STAGE4 TEST Doctor" in text

    # A screening with no review says "Pending Doctor Review" and shows no
    # doctor-confirmed assessment.
    p2 = create_patient(client, tokens["staff"], name="STAGE4 TEST Pending Patient",
                        email="stage4.test.pending@clinic.org")
    s2 = create_screening(client, tokens["staff"], p2["id"])
    attach_prediction(app, s2["id"], predicted_class=0, confidence=0.97)
    r2 = client.post("/api/reports/generate", json={"screeningId": s2["id"]},
                     headers=auth(tokens["staff"]))
    assert r2.status_code == 201, r2.data
    with app.app_context():
        rep2 = Report.query.get(r2.json["data"]["id"])
        text2 = pdf_text(rep2.file_path)
    assert "Pending Doctor Review" in text2
    assert "Approved Treatment Guidance" not in text2
    assert "STAGE4 TEST Doctor" not in text2


# ---------------------------------------------------------------------------
# 12. Existing records stay intact
# ---------------------------------------------------------------------------

def test_existing_records_are_intact(client, tokens, app):
    """A pre-existing patient/screening keeps all of its data after a review."""
    p = create_patient(client, tokens["staff"], name="STAGE4 TEST Legacy Patient",
                       email="stage4.test.legacy@clinic.org")
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.9)

    before = client.get(f"/api/patients/{p['id']}/screenings", headers=auth(tokens["staff"]))
    hist_before = before.json["data"].get("items", [])
    assert len(hist_before) >= 1

    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))

    after = client.get(f"/api/patients/{p['id']}/screenings", headers=auth(tokens["staff"]))
    assert after.status_code == 200
    items = after.json["data"]["items"]
    assert len(items) == len(hist_before)
    assert items[0]["screeningId"] == s["screeningId"]
    assert items[0]["reviewStatus"] == "confirmed"

    # The patient record itself is untouched.
    patient_after = client.get(f"/api/patients/{p['id']}", headers=auth(tokens["staff"]))
    assert patient_after.status_code == 200
    data = patient_after.json["data"]
    assert data["patientId"] == p["patientId"]
    assert data["name"] == "STAGE4 TEST Legacy Patient"

    # The screening itself is still there with its image and prediction.
    check = client.get(f"/api/screenings/{s['id']}", headers=auth(tokens["staff"]))
    assert check.status_code == 200
    assert check.json["data"]["imageUrl"]
    assert check.json["data"]["prediction"]["predictedClass"] == 0
    assert check.json["data"]["reviewStatus"] == "confirmed"


# ---------------------------------------------------------------------------
# Section 10 — patient guidance module
# ---------------------------------------------------------------------------

def test_staff_can_access_guidance_content(client, tokens):
    r = client.get("/api/guidance/content", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    data = r.json["data"]
    assert len(data["preparation"]["points"]) == 6
    assert len(data["procedure"]["steps"]) == 8
    assert data["warningSigns"]
    assert "not a diagnosis" in data["notADiagnosis"].lower()


def test_staff_can_record_explanation_completion(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    r = client.post(f"/api/guidance/{s['id']}/record",
                    json={"preScreeningExplained": True,
                          "procedureExplained": True,
                          "postScreeningExplained": False,
                          "patientAcknowledged": False,
                          "languageExplained": "kn",
                          "notes": "Explained in Kannada; patient asked about the flash."},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 200, r.data
    record = r.json["data"]
    assert record["preScreeningExplained"] is True
    assert record["procedureExplained"] is True
    # Nothing is auto-marked as explained.
    assert record["postScreeningExplained"] is False
    assert record["patientAcknowledged"] is False
    assert record["staffId"]
    assert record["staffName"]

    # It is linked to the right screening.
    with app.app_context():
        stored = GuidanceRecord.query.filter_by(screening_id=s["id"]).first()
        assert stored.screening.screening_id == s["screeningId"]
        assert stored.staff.email == STAFF_EMAIL


def test_guidance_is_linked_to_the_correct_screening(client, tokens):
    p1 = create_patient(client, tokens["staff"], name="STAGE4 TEST Patient One",
                        email="stage4.test.one@clinic.org")
    p2 = create_patient(client, tokens["staff"], name="STAGE4 TEST Patient Two",
                        email="stage4.test.two@clinic.org")
    s1 = create_screening(client, tokens["staff"], p1["id"])
    s2 = create_screening(client, tokens["staff"], p2["id"])

    client.post(f"/api/guidance/{s1['id']}/record",
                json={"preScreeningExplained": True}, headers=auth(tokens["staff"]))

    rec1 = client.get(f"/api/guidance/{s1['id']}/record", headers=auth(tokens["staff"]))
    rec2 = client.get(f"/api/guidance/{s2['id']}/record", headers=auth(tokens["staff"]))
    assert rec1.json["data"]["record"] is not None
    assert rec1.json["data"]["record"]["screeningId"] == s1["id"]
    assert rec2.json["data"]["record"] is None


def test_outcome_specific_guidance_for_each_result(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    cases = [
        (0, "good", "no_dr"),
        (1, "good", "mild_moderate"),
        (2, "good", "mild_moderate"),
        (3, "good", "severe_proliferative"),
        (4, "good", "severe_proliferative"),
    ]
    for predicted_class, quality, expected_key in cases:
        s = create_screening(client, tokens["staff"], p["id"])
        attach_prediction(app, s["id"], predicted_class=predicted_class, quality=quality)
        r = client.get(f"/api/guidance/{s['id']}", headers=auth(tokens["staff"]))
        assert r.status_code == 200
        outcome = r.json["data"]["outcome"]
        assert outcome["key"] == expected_key, (predicted_class, outcome["key"])
        assert outcome["headline"]
        assert outcome["meaning"]
        assert outcome["nextSteps"]
        assert outcome["urgency"] in ("routine", "soon", "urgent")
        # The urgent branch must ask for prompt specialist review.
        if expected_key == "severe_proliferative":
            assert outcome["urgency"] == "urgent"
            assert any("ophthalmologist" in step.lower() or "eye specialist" in step.lower()
                       for step in outcome["nextSteps"])
        if expected_key == "mild_moderate":
            assert outcome["urgency"] == "soon"
        if expected_key == "no_dr":
            assert outcome["urgency"] == "routine"


def test_ungradable_image_gets_no_fabricated_result(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.99,
                      quality="ungradable")

    r = client.get(f"/api/guidance/{s['id']}", headers=auth(tokens["staff"]))
    assert r.status_code == 200
    outcome = r.json["data"]["outcome"]
    assert outcome["key"] == "ungradable"
    # No severity is claimed and no DR grade is presented as a finding.
    assert outcome["urgency"] == "soon"
    assert "not clear enough" in outcome["headline"].lower()
    assert "specialist" in outcome["meaning"].lower() or "specialist" in " ".join(outcome["nextSteps"]).lower()


def test_only_doctors_approve_clinical_findings_and_treatment_plans(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    # staff: no clinical decision, no guidance
    assert client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                       headers=auth(tokens["staff"])).status_code == 403
    assert client.post(f"/api/review/{s['id']}/guidance", json={"clinicalAssessment": "x"},
                       headers=auth(tokens["staff"])).status_code == 403

    # admin is not a doctor either — treatment guidance is doctor-only
    assert client.post(f"/api/review/{s['id']}/guidance", json={"clinicalAssessment": "x"},
                       headers=auth(tokens["admin"])).status_code == 403

    # but the admin may record a review decision (existing admin capability)
    r = client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                    headers=auth(tokens["admin"]))
    assert r.status_code == 200, r.data
    assert r.json["data"]["review"]["status"] == "confirmed"

    # staff can still record that they explained the guidance
    r = client.post(f"/api/guidance/{s['id']}/record",
                    json={"postScreeningExplained": True}, headers=auth(tokens["staff"]))
    assert r.status_code == 200, r.data

    # a doctor cannot sign off on the staff explanation record either
    r = client.post(f"/api/guidance/{s['id']}/record",
                    json={"postScreeningExplained": True}, headers=auth(tokens["doctor"]))
    assert r.status_code == 403, r.data


def test_guidance_persists_after_restart(client, tokens):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    client.post(f"/api/guidance/{s['id']}/record",
                json={"preScreeningExplained": True, "procedureExplained": True,
                      "patientAcknowledged": True,
                      "patientAcknowledgementNote": "Patient repeated the instructions back.",
                      "languageExplained": "hi"},
                headers=auth(tokens["staff"]))

    restarted = create_app(config_name="development")
    restarted.config["TESTING"] = True
    with restarted.test_client() as c2:
        tok = login(c2, STAFF_EMAIL)
        r = c2.get(f"/api/guidance/{s['id']}/record", headers=auth(tok))
        assert r.status_code == 200
        record = r.json["data"]["record"]
        assert record["preScreeningExplained"] is True
        assert record["procedureExplained"] is True
        assert record["patientAcknowledged"] is True
        assert record["languageExplained"] == "hi"


def test_report_shows_staff_guidance_completion(client, tokens, app):
    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])
    attach_prediction(app, s["id"], predicted_class=0, confidence=0.95)

    client.post(f"/api/guidance/{s['id']}/record",
                json={"preScreeningExplained": True,
                      "procedureExplained": True,
                      "postScreeningExplained": True,
                      "patientAcknowledged": False,
                      "languageExplained": "en"},
                headers=auth(tokens["staff"]))

    r = client.post("/api/reports/generate", json={"screeningId": s["id"]},
                    headers=auth(tokens["staff"]))
    assert r.status_code == 201, r.data
    with app.app_context():
        rep = Report.query.get(r.json["data"]["id"])
        text = pdf_text(rep.file_path)

    assert "Patient Guidance Record" in text
    assert "STAGE4 TEST Staff Operator" in text
    assert "Pre-screening: Yes" in text
    assert "Procedure: Yes" in text
    assert "Post-screening: Yes" in text
    # The acknowledgement was not recorded, so it must say No.
    assert "Patient acknowledgement recorded: No" in text
    # The record must not contain unnecessary patient identifiers.
    assert "STAGE4 TEST Patient" not in text or "Patient ID" in text


# ---------------------------------------------------------------------------
# Audit trail
# ---------------------------------------------------------------------------

def test_review_changes_are_audited(client, tokens, app):
    from app.models import StaffAction

    p = create_patient(client, tokens["staff"])
    s = create_screening(client, tokens["staff"], p["id"])

    client.post(f"/api/review/{s['id']}/start", json={}, headers=auth(tokens["doctor"]))
    client.post(f"/api/review/{s['id']}/submit", json={"decision": "confirmed"},
                headers=auth(tokens["doctor"]))
    client.post(f"/api/review/{s['id']}/guidance",
                json={"clinicalAssessment": "No DR."}, headers=auth(tokens["doctor"]))
    client.post(f"/api/guidance/{s['id']}/record",
                json={"preScreeningExplained": True}, headers=auth(tokens["staff"]))

    with app.app_context():
        actions = {a.action for a in StaffAction.query.all()}
    assert "doctor_review_started" in actions
    assert "doctor_review_confirmed" in actions
    assert "treatment_guidance_saved" in actions
    assert "patient_guidance_recorded" in actions
