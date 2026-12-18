"""Offline preflight for DR Vision AI.

Verifies — WITHOUT any network access — that everything needed to run the
application locally is present:

  1. Required Python packages in the active interpreter (the project venv).
  2. The real DRVisionAICNN checkpoint at data/model/dr_vision_ai_model.pth.
  3. Supporting runtime files (evaluation report, SQLite database location).
  4. The built frontend in backend/dist (warning only).

Used by launch-dr-vision-ai.bat. Exit code 0 = ready, 1 = something required
is missing. Never downloads anything.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

# (module import name, pip package name)
REQUIRED_MODULES = [
    ("flask", "Flask"),
    ("flask_sqlalchemy", "Flask-SQLAlchemy"),
    ("sqlalchemy", "SQLAlchemy"),
    ("werkzeug", "Werkzeug"),
    ("jwt", "PyJWT"),
    ("dotenv", "python-dotenv"),
    ("argon2", "argon2-cffi"),
    ("torch", "torch"),
    ("cv2", "opencv-python-headless"),
    ("numpy", "numpy"),
    ("PIL", "Pillow"),
    ("reportlab", "reportlab"),
]

# python-multipart exposes either module name depending on version.
OPTIONAL_MODULES = [
    (("multipart", "python_multipart"), "python-multipart"),
    (("requests",), "requests"),
    (("pytest",), "pytest"),
]

MODEL_PATH = BACKEND_DIR / "data" / "model" / "dr_vision_ai_model.pth"
MODEL_METRICS_PATH = BACKEND_DIR / "data" / "model" / "evaluation_report.json"
DIST_INDEX = BACKEND_DIR / "dist" / "index.html"


def _has_module(names) -> bool:
    if isinstance(names, str):
        names = (names,)
    for name in names:
        try:
            if importlib.util.find_spec(name) is not None:
                return True
        except (ImportError, ValueError):
            continue
    return False


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    print("DR Vision AI - offline preflight (no network access)")
    print("-" * 60)

    # 1. Python packages
    print("[1/4] Python dependencies")
    for module, package in REQUIRED_MODULES:
        if _has_module(module):
            print(f"      OK      {package}")
        else:
            print(f"      MISSING {package}  (import '{module}' failed)")
            errors.append(
                f"Python package '{package}' is not installed in this interpreter. "
                f"Install it once while online: pip install {package}"
            )
    for names, package in OPTIONAL_MODULES:
        state = "OK     " if _has_module(names) else "missing"
        print(f"      {state} {package} (optional)")

    # 2. Model checkpoint
    print("[2/4] AI model checkpoint (DRVisionAICNN, 384x384)")
    if MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0:
        size_kb = MODEL_PATH.stat().st_size // 1024
        print(f"      OK      {MODEL_PATH.name} ({size_kb} KB)")
    else:
        print(f"      MISSING {MODEL_PATH}")
        errors.append(
            f"Model checkpoint not found at {MODEL_PATH}. "
            f"Place dr_vision_ai_model.pth there — screening cannot run without it."
        )

    # 3. Supporting runtime files
    print("[3/4] Runtime data")
    if MODEL_METRICS_PATH.is_file():
        print(f"      OK      {MODEL_METRICS_PATH.name}")
    else:
        print(f"      WARN    {MODEL_METRICS_PATH.name} missing (model evaluation page will report unavailable)")
        warnings.append("evaluation_report.json missing - Model Performance page will show 'unavailable'.")

    data_dir = BACKEND_DIR / "data"
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        probe = data_dir / ".preflight_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"      OK      data directory writable: {data_dir}")
    except OSError as exc:
        print(f"      ERROR   data directory not writable: {data_dir} ({exc})")
        errors.append(f"Data directory not writable: {data_dir} ({exc})")

    # 4. Frontend build (warning only - backend still serves API without it)
    print("[4/4] Frontend build")
    if DIST_INDEX.is_file():
        print(f"      OK      {DIST_INDEX}")
    else:
        print(f"      WARN    {DIST_INDEX} missing - UI will not be served.")
        warnings.append(
            "Frontend build missing. Rebuild once (online or offline): "
            "cd frontend && npm.cmd run build"
        )

    print("-" * 60)
    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        for e in errors:
            print(f"[ERROR] {e}")
        print("RESULT: NOT READY - fix the errors above, then run the launcher again.")
        return 1

    print("RESULT: READY - all required local components found. No downloads needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
