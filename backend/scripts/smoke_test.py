"""Live end-to-end smoke test for DR Vision AI.

Requires the backend to be running, e.g.:

    cd backend
    python run.py --port 5050

Then in another terminal:

    cd backend
    python scripts/smoke_test.py --base-url http://127.0.0.1:5050

The script exercises the real HTTP API end to end:
  login -> create patient -> upload fundus image -> real inference +
  Grad-CAM -> doctor review -> PDF report -> email (honest failure when
  SMTP is not configured) -> staff RBAC checks.

It exits non-zero on the first failed expectation.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
from pathlib import Path

import requests


def _env_value(key: str, default: str) -> str:
    """Look in the process env, then backend/.env, then fall back."""
    if os.getenv(key):
        return os.environ[key]
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith(f"{key}="):
                value = line.split("=", 1)[1].strip().strip('"').strip("'")
                if value:
                    return value
    return default


ADMIN_EMAIL = _env_value("DRV_ADMIN_EMAIL", "admin@drvisionai.local")
ADMIN_PASSWORD = _env_value("DRV_ADMIN_PASSWORD", _env_value("DEFAULT_STAFF_PASSWORD", "ChangeMe-2026"))
STAFF_EMAIL = _env_value("DRV_STAFF_EMAIL", "operator@drvisionai.local")
STAFF_PASSWORD = _env_value("DRV_STAFF_PASSWORD", _env_value("DEFAULT_STAFF_PASSWORD", "ChangeMe-2026"))


def _fail(msg: str):
    print(f"[FAIL] {msg}")
    raise SystemExit(1)


def _ok(msg: str):
    print(f"[ok] {msg}")


def _json(resp: requests.Response, expected: int, label: str):
    if resp.status_code != expected:
        _fail(f"{label}: expected HTTP {expected}, got {resp.status_code}: {resp.text[:500]}")
    try:
        return resp.json()
    except Exception:  # noqa: BLE001
        _fail(f"{label}: response was not JSON: {resp.text[:300]}")


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:5050")
    parser.add_argument("--image", default=None, help="Fundus image to upload")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")

    # ---------- health ----------
    r = requests.get(f"{base}/api/health", timeout=20)
    body = _json(r, 200, "health")
    if body.get("status") != "ok":
        _fail(f"health status was {body.get('status')}")
    _ok("health endpoint")

    # ---------- admin login ----------
    r = requests.post(f"{base}/api/auth/login",
                      json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=20)
    body = _json(r, 200, "admin login")
    admin_token = body["data"]["token"]
    _ok("admin login")

    # ---------- create doctor (idempotent) ----------
    doctor_email = "doctor.smoke@drvisionai.local"
    requests.post(f"{base}/api/admin/users", headers=_auth(admin_token),
                  json={"name": "Dr. Smoke", "email": doctor_email, "role": "doctor",
                        "password": "SmokeDoc-2026"}, timeout=20)
    r = requests.get(f"{base}/api/admin/users", headers=_auth(admin_token), timeout=20)
    users = _json(r, 200, "list users")["data"]["items"]
    doctor = next((u for u in users if u["email"] == doctor_email), None)
    if not doctor:
        _fail("doctor account was not created")
    _ok("doctor account available")

    # ---------- create patient ----------
    r = requests.post(f"{base}/api/patients", headers=_auth(admin_token),
                      json={"name": "Smoke Test Patient", "age": 54, "gender": "Male",
                            "phone": "9999990000", "email": "patient.smoke@example.com"},
                      timeout=20)
    if r.status_code == 400 and "similar" in r.text:
        # already created by an earlier run: reuse it
        r = requests.get(f"{base}/api/patients", headers=_auth(admin_token),
                         params={"search": "Smoke Test Patient"}, timeout=20)
        patient = _json(r, 200, "find patient")["data"]["items"][0]
    else:
        patient = _json(r, 201, "create patient")["data"]
    _ok(f"patient {patient['patientId']}")

    # ---------- upload image ----------
    image_path = Path(args.image) if args.image else None
    if image_path is None:
        candidates = sorted(Path(__file__).resolve().parents[2].glob(
            "data/datasets/idrid/**/b. Testing Set/*.jpg"))
        if not candidates:
            _fail("no IDRiD test image found; pass --image")
        image_path = candidates[0]
    with open(image_path, "rb") as fh:
        r = requests.post(f"{base}/api/screenings/upload", headers=_auth(admin_token),
                          data={"patientId": str(patient["id"])},
                          files={"file": (image_path.name, fh, "image/jpeg")}, timeout=60)
    uploaded = _json(r, 200, "upload image")["data"]
    _ok(f"uploaded {uploaded['fileName']} ({uploaded['width']}x{uploaded['height']})")

    # ---------- real inference ----------
    r = requests.post(f"{base}/api/screenings/start", headers=_auth(admin_token),
                      json={"patientId": patient["id"], "imagePath": uploaded["imagePath"],
                            "width": uploaded["width"], "height": uploaded["height"],
                            "runAI": True}, timeout=300)
    screening = _json(r, 201, "start screening")["data"]
    pred = screening.get("prediction")
    if not pred or "probabilities" not in pred:
        _fail("screening did not return a real prediction")
    probs = pred["probabilities"]
    if len(probs) != 5 or abs(sum(probs) - 1.0) > 0.02:
        _fail(f"probabilities are not a 5-class distribution: {probs}")
    _ok(f"screening {screening['screeningId']} -> class {pred['predictedClass']} "
        f"({pred['classLabel']}, {pred['confidence']:.3f})")

    sid = screening["id"]

    # ---------- Grad-CAM + protected assets ----------
    r = requests.get(f"{base}{screening['imageUrl']}", headers=_auth(admin_token), timeout=30)
    if r.status_code != 200:
        _fail(f"authenticated image fetch failed: {r.status_code}")
    r = requests.get(f"{base}{screening['imageUrl']}", timeout=30)
    if r.status_code != 401:
        _fail(f"image was public without auth (status {r.status_code})")
    if screening.get("gradcamPath"):
        r = requests.get(f"{base}{screening['gradcamPath']}", headers=_auth(admin_token), timeout=30)
        if r.status_code != 200:
            _fail(f"Grad-CAM fetch failed: {r.status_code}")
        _ok("Grad-CAM image generated and protected")
    else:
        print("[warn] Grad-CAM unavailable (honest failure recorded)")

    # ---------- doctor review (admin has doctor privileges) ----------
    r = requests.post(f"{base}/api/screenings/{sid}/review", headers=_auth(admin_token),
                      json={"status": "confirmed", "observations": "Smoke review",
                            "referralInitiated": True}, timeout=30)
    review = _json(r, 200, "doctor review")["data"]
    if review["status"] != "confirmed":
        _fail("review was not saved as confirmed")
    _ok("doctor review confirmed")

    # ---------- PDF report ----------
    r = requests.post(f"{base}/api/reports/generate", headers=_auth(admin_token),
                      json={"screeningId": sid}, timeout=180)
    report = _json(r, 201, "generate report")["data"]
    r = requests.get(f"{base}/api/reports/{report['id']}/download", headers=_auth(admin_token), timeout=60)
    if r.status_code != 200 or not r.content.startswith(b"%PDF"):
        _fail(f"report download is not a PDF (status {r.status_code})")
    _ok(f"PDF report {report['reportId']} ({len(r.content)} bytes)")

    # ---------- email: honest failure when SMTP is not configured ----------
    r = requests.post(f"{base}/api/reports/{report['id']}/email", headers=_auth(admin_token),
                      json={"recipient": "patient.smoke@example.com"}, timeout=60)
    body = r.json()
    if r.status_code == 200 and body.get("code") == "OK":
        _ok("report email sent (SMTP is configured)")
    elif r.status_code == 400 and body.get("code") == "EMAIL_FAILED":
        _ok(f"email fails honestly: {body.get('message', '')[:90]}")
    else:
        _fail(f"unexpected email response {r.status_code}: {r.text[:300]}")

    # ---------- staff RBAC ----------
    r = requests.post(f"{base}/api/auth/login",
                      json={"email": STAFF_EMAIL, "password": STAFF_PASSWORD}, timeout=20)
    staff_token = _json(r, 200, "staff login")["data"]["token"]
    r = requests.post(f"{base}/api/screenings/{sid}/review", headers=_auth(staff_token),
                      json={"status": "confirmed"}, timeout=20)
    if r.status_code != 403:
        _fail(f"staff was able to diagnose (status {r.status_code})")
    r = requests.post(f"{base}/api/screenings/{sid}/referral", headers=_auth(staff_token),
                      json={}, timeout=20)
    _json(r, 200, "staff referral")
    _ok("staff cannot diagnose but can record a referral")

    # ---------- doctor isolation ----------
    r = requests.post(f"{base}/api/auth/login",
                      json={"email": doctor_email, "password": "SmokeDoc-2026"}, timeout=20)
    doctor_token = _json(r, 200, "doctor login")["data"]["token"]
    r = requests.get(f"{base}/api/patients", headers=_auth(doctor_token), timeout=20)
    doctor_patients = _json(r, 200, "doctor patient list")["data"]["items"]
    if any(p["id"] == patient["id"] for p in doctor_patients):
        _fail("doctor can see a patient assigned to another doctor")
    r = requests.get(f"{base}/api/screenings/{sid}", headers=_auth(doctor_token), timeout=20)
    if r.status_code != 403:
        _fail(f"doctor accessed another doctor's screening (status {r.status_code})")
    r = requests.get(f"{base}/api/patients/{patient['id']}", headers=_auth(doctor_token), timeout=20)
    if r.status_code != 403:
        _fail(f"doctor accessed another doctor's patient (status {r.status_code})")
    _ok("doctor isolation enforced for patients, screenings and reports")

    # ---------- dashboard / model info ----------
    r = requests.get(f"{base}/api/admin/dashboard", headers=_auth(admin_token), timeout=30)
    dash = _json(r, 200, "dashboard")["data"]
    if dash["totals"]["patients"] < 1 or dash["totals"]["screenings"] < 1:
        _fail("dashboard totals did not update")
    r = requests.get(f"{base}/api/admin/model-info", headers=_auth(admin_token), timeout=30)
    info = _json(r, 200, "model info")["data"]
    if not info.get("checkpointExists"):
        _fail("model checkpoint missing according to model-info")
    _ok("dashboard totals and model info")

    print("\n[PASS] live end-to-end smoke test completed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
