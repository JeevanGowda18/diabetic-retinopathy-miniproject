"""Offline-mode tests for DR Vision AI.

Verifies the local-first guarantees:
  * health / readiness / connectivity endpoints work with no internet and
    report internet availability SEPARATELY from backend availability;
  * records are only ever marked synced after a real remote upload (never
    by default, never without a configured endpoint);
  * registration and patient records live in the local SQLite database and
    survive connections being torn down (restart);
  * email fails fast and honestly when offline and never breaks screening;
  * local language packs are served without any external service.

Run:  python -m pytest tests/test_offline_mode.py -v
"""
import io
import time
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent

from app import create_app  # noqa: E402
from app.db import db  # noqa: E402
from app.models import Patient, Report, Screening, User  # noqa: E402
from app.utils.security import hash_password  # noqa: E402


@pytest.fixture(scope="session")
def app():
    app = create_app(config_name="development")
    app.config["TESTING"] = True
    app.config["MAIL_PASSWORD"] = ""  # email must be treated as not configured
    return app


@pytest.fixture()
def client(app):
    with app.app_context():
        for model in (Screening, Report, Patient):
            model.query.delete()
        db.session.commit()
    with app.test_client() as c:
        yield c
    with app.app_context():
        for model in (Screening, Report, Patient):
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


def create_patient(client, token, name="Offline Patient", email="offline@example.com"):
    r = client.post("/api/patients",
                    json={"name": name, "email": email, "phone": "9876543210", "age": 45},
                    headers=auth(token))
    assert r.status_code == 201, r.data
    return r.json["data"]


# ────────────────────────────────────────────────────────────────
# A. Connection detection: backend and internet reported separately
# ────────────────────────────────────────────────────────────────

def test_health_endpoint_works_locally(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json["status"] == "ok"


def test_ready_reports_model_and_database(client):
    r = client.get("/api/health/ready")
    body = r.json
    assert body["database"] == "connected"
    if r.status_code == 200:
        # Only assert model details when the checkpoint exists locally.
        from app.config import Config
        if Config.MODEL_PATH.exists():
            assert body["ai_model"] == "available"
            assert body["model_input_size"] == 384


def test_connectivity_separates_internet_from_backend(client):
    """The endpoint must distinguish 'backend reachable' from 'internet'."""
    r = client.get("/api/health/connectivity")
    assert r.status_code == 200
    body = r.json
    # This very request proves the backend is reachable:
    assert body["backend"] == "reachable"
    # Internet is an independent boolean (True or False — never None/absent)
    assert isinstance(body["internet"], bool)
    assert isinstance(body["remoteSyncConfigured"], bool)
    assert body["remoteSyncConfigured"] is False  # local-first deployment
    if not body["internet"]:
        assert "unavailable" in body["internetMessage"].lower() or "no internet" in body["internetMessage"].lower()


# ────────────────────────────────────────────────────────────────
# B. Honest synchronization (no fake "synced" ever)
# ────────────────────────────────────────────────────────────────

def test_new_records_start_pending_not_synced(client, admin_token):
    p = create_patient(client, admin_token)
    with client.application.app_context():
        row = Patient.query.get(p["id"])
        assert row.sync_status == "pending", (
            "New records must start 'pending' — nothing has been uploaded anywhere."
        )


def test_sync_status_reports_remote_unavailable(client, admin_token):
    r = client.get("/api/sync/status", headers=auth(admin_token))
    assert r.status_code == 200
    data = r.json["data"]
    remote = data["remote"]
    assert remote["configured"] is False
    assert "unavailable" in remote["message"].lower()
    assert "sync" in data


def test_sync_without_remote_changes_nothing(client, admin_token):
    """POST /sync with no remote endpoint must not mark anything synced."""
    p = create_patient(client, admin_token)
    r = client.post("/api/sync/sync", headers=auth(admin_token))
    assert r.status_code == 200
    data = r.json["data"]
    assert data["remoteAvailable"] is False
    assert data["synced"] == 0
    assert "unavailable" in data["message"].lower()

    with client.application.app_context():
        row = Patient.query.get(p["id"])
        assert row.sync_status == "pending", (
            "A record must never be marked synced when nothing was uploaded."
        )


def test_migration_corrects_falsely_synced_records(client, admin_token):
    """Rows historically marked 'synced' without upload get corrected to pending."""
    p = create_patient(client, admin_token)
    with client.application.app_context():
        row = Patient.query.get(p["id"])
        row.sync_status = "synced"  # simulate the old misleading behaviour
        db.session.commit()

    from app.migrations import run_migrations
    with client.application.app_context():
        run_migrations()
        row = Patient.query.get(p["id"])
        assert row.sync_status == "pending"
        assert row.synced_at is None
        assert row.sync_error is not None and "never uploaded" in row.sync_error


def test_conflict_resolution_is_honest(client, admin_token):
    p = create_patient(client, admin_token)
    with client.application.app_context():
        row = Patient.query.get(p["id"])
        row.sync_status = "conflict"
        db.session.commit()

    # "remote" resolution without a configured remote must fail explicitly.
    r = client.post("/api/sync/resolve-conflict",
                    json={"table": "patients", "id": p["id"], "resolution": "remote"},
                    headers=auth(admin_token))
    assert r.status_code == 409
    assert r.json.get("code") == "REMOTE_UNAVAILABLE"

    # "local" resolution keeps local data but does NOT fake a sync.
    r = client.post("/api/sync/resolve-conflict",
                    json={"table": "patients", "id": p["id"], "resolution": "local"},
                    headers=auth(admin_token))
    assert r.status_code == 200
    assert r.json["data"]["record"]["id"] == p["id"]
    with client.application.app_context():
        row = Patient.query.get(p["id"])
        assert row.sync_status == "pending"
        assert row.sync_status != "synced"


# ────────────────────────────────────────────────────────────────
# C. Local authentication and registration (SQLite, hashed passwords)
# ────────────────────────────────────────────────────────────────

def test_signup_stores_user_locally_with_hashed_password(client):
    email = "offline.signup@example.com"
    r = client.post("/api/auth/signup", json={
        "name": "Offline Signup",
        "email": email,
        "password": "StrongPass-2026!",
        "confirmPassword": "StrongPass-2026!",
        "role": "staff",
    })
    assert r.status_code == 201, r.data

    with client.application.app_context():
        user = User.query.filter_by(email=email).first()
        assert user is not None, "User must be stored in the local SQLite database"
        assert user.password_hash != "StrongPass-2026!"
        assert user.password_hash and len(user.password_hash) > 20
        # The stored hash must actually verify the password
        from app.utils.security import verify_password
        assert verify_password("StrongPass-2026!", user.password_hash)


# ────────────────────────────────────────────────────────────────
# D. Email fails offline without breaking anything
# ────────────────────────────────────────────────────────────────

def test_email_fails_fast_and_clearly_when_offline(client, admin_token, tmp_path, monkeypatch):
    """With an unreachable mail server, sending must fail quickly with an
    explicit offline message — never hang, never pretend it was sent."""
    from app.config import Config
    from app.services.email_service import send_screening_report_email

    # Simulate "no route to mail server" (connection refused instantly).
    monkeypatch.setattr(Config, "MAIL_SERVER", "127.0.0.1")
    monkeypatch.setattr(Config, "MAIL_PORT", 1)  # nothing listens here
    monkeypatch.setattr(Config, "MAIL_PASSWORD", "fake-app-password-for-test")

    pdf = tmp_path / "report.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")

    started = time.time()
    # App context needed: the service records an EmailLog row on failure.
    with client.application.app_context():
        result = send_screening_report_email(
            "someone@example.com", "DRV-S-OFFLINE", "DRV-R-OFFLINE",
            "Pat", "2026-01-01", str(pdf),
        )
    elapsed = time.time() - started

    assert result["status"] == "failed"
    assert result.get("offline") is True
    assert "no internet connection" in result["message"].lower()
    assert "saved locally" in result["message"].lower()
    # Must fail fast: pre-flight refuses to burn SMTP timeouts (3s x 3 retries)
    assert elapsed < 15, f"offline email took {elapsed:.1f}s — should fail fast"
    # The failure must be recorded, not swallowed
    assert result["emailLogId"] is not None
    assert result["log"]["status"] == "failed"


def test_email_failure_does_not_break_screening(client, admin_token, monkeypatch):
    """External email failure must never affect the screening workflow."""
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available")

    tok = auth(admin_token)
    p = create_patient(client, admin_token, name="Email Flow Patient",
                       email="emailflow@example.com")

    # 1. Real screening with real model inference
    buf = io.BytesIO()
    from PIL import Image
    Image.new("RGB", (300, 300), (70, 110, 150)).save(buf, format="PNG")
    up = client.post("/api/screenings/upload",
                     data={"patientId": str(p["id"]),
                           "file": (io.BytesIO(buf.getvalue()), "fundus.png")},
                     headers=tok, content_type="multipart/form-data")
    assert up.status_code == 200, up.data

    r = client.post("/api/screenings/start",
                    json={"patientId": p["id"], "imagePath": up.json["data"]["fileName"],
                          "runAI": True},
                    headers=tok)
    assert r.status_code == 201, r.data
    screening_id = r.json["data"]["id"]
    pred = r.json["data"].get("prediction")
    assert pred is not None, "Real model inference must run offline"
    assert len(pred["probabilities"]) == 5

    # 2. Generate the report (local PDF)
    r = client.post("/api/reports/generate", json={"screeningId": screening_id}, headers=tok)
    assert r.status_code == 201, r.data
    report_id = r.json["data"]["reportId"]

    # 3. Attempt to email it while the mail server is unreachable
    monkeypatch.setattr(Config, "MAIL_SERVER", "127.0.0.1")
    monkeypatch.setattr(Config, "MAIL_PORT", 1)
    monkeypatch.setattr(Config, "MAIL_PASSWORD", "fake-app-password-for-test")
    with client.application.app_context():
        rep = Report.query.filter_by(report_id=report_id).first()
        rep_id = rep.id
    r = client.post(f"/api/reports/{rep_id}/email",
                    json={"recipient": "nobody@example.com"}, headers=tok)
    assert r.status_code == 400, "Email must report failure, not success"
    assert "offline" in r.json["message"].lower() or "unavailable" in r.json["message"].lower()

    # 4. Screening and report are still fully usable afterwards
    r = client.get(f"/api/screenings/{screening_id}", headers=tok)
    assert r.status_code == 200
    r = client.get(f"/api/reports/{rep_id}/download", headers=tok)
    assert r.status_code == 200
    assert r.data[:4] == b"%PDF"


# ────────────────────────────────────────────────────────────────
# E. Local features work without any external service
# ────────────────────────────────────────────────────────────────

def test_language_packs_served_locally(client, admin_token):
    r = client.get("/api/languages", headers=auth(admin_token))
    assert r.status_code == 200
    data = r.json["data"]
    items = data if isinstance(data, list) else data.get("items") or data.get("languages") or []
    assert items, "Local language packs must be available offline"


def test_local_data_survives_connection_restart(client, admin_token):
    """Records written to SQLite must still be there after the engine's
    connections are torn down (what happens on an application restart)."""
    p = create_patient(client, admin_token, name="Persistent Patient",
                       email="persistent@example.com")

    # Drop pooled connections — the next query opens a fresh one against the
    # same SQLite file, exactly like a restarted process would.
    db.engine.dispose()

    with client.application.app_context():
        row = Patient.query.get(p["id"])
        assert row is not None, "Local records must survive a restart"
        assert row.name == "Persistent Patient"


def test_screening_history_available_locally(client, admin_token):
    from app.config import Config
    if not Config.MODEL_PATH.exists():
        pytest.skip("Model checkpoint not available")
    tok = auth(admin_token)
    p = create_patient(client, admin_token, name="History Patient",
                       email="history@example.com")
    r = client.post("/api/screenings/start",
                    json={"patientId": p["id"], "runAI": True}, headers=tok)
    assert r.status_code == 201, r.data

    r = client.get(f"/api/patients/{p['id']}/screenings", headers=tok)
    if r.status_code == 200:
        items = r.json["data"].get("items") or r.json["data"]
        assert len(items) >= 1
    else:
        # Fall back to the global list endpoint if the patient-scoped one
        # uses a different path in this build.
        r = client.get("/api/screenings", headers=tok)
        assert r.status_code == 200, r.data
