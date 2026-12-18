"""End-to-end test: login -> patient -> upload -> AI screening -> Grad-CAM -> PDF report."""
import json
import os
import sys

os.chdir(r"C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend")
sys.path.insert(0, r"C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend")

from dotenv import load_dotenv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

from app import create_app

app = create_app()
TEST_IMG = r"C:\Users\druva\OneDrive\Desktop\mini\diabetic-retinopathy-miniproject\backend\data\uploads\p1_img3_20261218_042500.jpeg"

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


with app.test_client() as client:
    print("== 1. Health ==")
    r = client.get("/api/health")
    check("health 200", r.status_code == 200, r.get_data(as_text=True)[:120])

    r = client.get("/api/health/ready")
    ready = r.get_json() or {}
    check("ready 200", r.status_code == 200, f"model={ready.get('ai_model')} size={ready.get('model_input_size')}")
    check("input size 384", ready.get("model_input_size") == 384, str(ready.get("model_input_size")))

    print("== 2. Login ==")
    r = client.post("/api/auth/login", json={"email": "admin@drvisionai.local", "password": "ChangeMe-2026"})
    check("login 200", r.status_code == 200, f"status={r.status_code}")
    token = ((r.get_json() or {}).get("data") or {}).get("token")
    H = {"Authorization": f"Bearer {token}"}

    print("== 3. Patient ==")
    r = client.get("/api/patients/", headers=H)
    pdata = (r.get_json() or {}).get("data") or {}
    patients = pdata.get("items") or []
    if patients:
        patient_id = patients[0]["id"]
        check("patient exists", True, f"id={patient_id}")
    else:
        r = client.post("/api/patients/", json={"name": "E2E Test Patient", "age": 50, "gender": "Male"}, headers=H)
        check("patient created", r.status_code in (200, 201), f"status={r.status_code}")
        patient_id = (r.get_json() or {}).get("data", {}).get("id")

    print("== 4. Upload image ==")
    with open(TEST_IMG, "rb") as fh:
        r = client.post(
            "/api/screenings/upload",
            data={"file": (fh, "e2e_fundus.jpeg"), "patientId": str(patient_id)},
            content_type="multipart/form-data",
            headers=H,
        )
    up = (r.get_json() or {}).get("data", {})
    check("upload accepted", r.status_code in (200, 201), f"status={r.status_code} file={up.get('fileName')}")
    image_path = up.get("fileName")

    print("== 5. Start screening with AI (DRVisionAICNN, 384x384) ==")
    r = client.post(
        "/api/screenings/start",
        json={"patientId": patient_id, "imagePath": image_path, "width": up.get("width"), "height": up.get("height"), "runAI": True},
        headers=H,
    )
    body = r.get_json() or {}
    data = body.get("data", {})
    check("screening start 201", r.status_code == 201, f"status={r.status_code} msg={body.get('message') or body.get('error')}")
    if r.status_code != 201:
        print("RESPONSE:", json.dumps(body, indent=2)[:800])
        raise SystemExit(1)

    screening_id = data.get("id")
    pred = data.get("prediction") or {}
    check("predicted class present", pred.get("predictedClass") is not None,
          f"{pred.get('classLabel')} conf={pred.get('confidence')}")
    check("5-class probabilities", len(pred.get("probabilities") or []) == 5,
          f"sum={sum(pred.get('probabilities') or []):.4f}")
    check("model arch DRVisionAICNN", pred.get("modelArch") == "DRVisionAICNN",
          str(pred.get("modelArch")))
    check("gradcamPath set", bool(data.get("gradcamPath")), str(data.get("gradcamPath")))
    check("gradcamHeatmapPath set", bool(data.get("gradcamHeatmapPath")), str(data.get("gradcamHeatmapPath")))
    check("gradcamExplanation set", bool(data.get("gradcamExplanation")),
          str(data.get("gradcamExplanation"))[:140])
    check("gradcam no error", not pred.get("gradcamError"), str(pred.get("gradcamError")))

    print("== 6. Grad-CAM files on disk ==")
    gc = data.get("gradcamPath") or ""
    hm = data.get("gradcamHeatmapPath") or ""
    overlay_file = Path("data/gradcam") / Path(gc).name if gc else None
    heatmap_file = Path("data/gradcam") / Path(hm).name if hm else None
    check("overlay file exists", bool(overlay_file and overlay_file.exists()), str(overlay_file))
    check("heatmap file exists", bool(heatmap_file and heatmap_file.exists()), str(heatmap_file))
    if overlay_file and overlay_file.exists() and heatmap_file and heatmap_file.exists():
        import cv2
        o = cv2.imread(str(overlay_file))
        h = cv2.imread(str(heatmap_file))
        check("overlay non-empty", o is not None and o.size > 0, f"shape={None if o is None else o.shape}")
        check("heatmap non-empty", h is not None and h.size > 0, f"shape={None if h is None else h.shape}")

    print("== 7. Screening GET + prediction endpoint ==")
    r = client.get(f"/api/screenings/{screening_id}", headers=H)
    g = (r.get_json() or {}).get("data", {})
    check("GET screening has gradcam fields", bool(g.get("gradcamPath") and g.get("gradcamHeatmapPath")),
          f"heatmap={g.get('gradcamHeatmapPath')}")

    r = client.get(f"/api/screenings/{screening_id}/prediction", headers=H)
    p = (r.get_json() or {}).get("data", {})
    check("prediction endpoint gradcamExplanation", bool(p.get("gradcamExplanation")),
          str(p.get("gradcamExplanation"))[:140])

    print("== 8. Static gradcam serving (auth'd) ==")
    if gc:
        fname = Path(gc).name
        r = client.get(f"/static/gradcam/{fname}", headers=H)
        check("overlay served 200", r.status_code == 200, f"status={r.status_code} bytes={len(r.data)}")
    if hm:
        fname = Path(hm).name
        r = client.get(f"/static/gradcam/{fname}", headers=H)
        check("heatmap served 200", r.status_code == 200, f"status={r.status_code} bytes={len(r.data)}")

    print("== 9. PDF report ==")
    r = client.post("/api/reports/generate", json={"screeningId": screening_id}, headers=H)
    rb = r.get_json() or {}
    check("report generated", r.status_code == 201, f"status={r.status_code} {rb.get('error') or ''}")
    report = rb.get("data") or {}
    if report.get("downloadUrl"):
        r = client.get(report["downloadUrl"], headers=H)
        is_pdf = r.data[:5] == b"%PDF-"
        check("report PDF downloaded", r.status_code == 200 and is_pdf,
              f"status={r.status_code} bytes={len(r.data)} pdf={is_pdf}")

print("\n== SUMMARY ==")
passed = sum(1 for _, ok, _ in results if ok)
print(f"{passed}/{len(results)} checks passed")
failed = [(n, d) for n, ok, d in results if not ok]
for n, d in failed:
    print(f"  FAILED: {n} — {d}")
sys.exit(0 if passed == len(results) else 1)
