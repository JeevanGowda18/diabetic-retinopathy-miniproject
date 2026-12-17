"""DR Vision AI backend entry point.

Usage:
    python run.py                 # development server (default)
    python run.py --port 8000 --debug
    python run.py --gunicorn      # production via gunicorn
"""
import argparse
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))
os.chdir(BACKEND_DIR)  # keep relative paths consistent

from app import create_app  # noqa: E402
from app.config import Config, ensure_directories  # noqa: E402
from app.ensure_runtime import ensure_model, ensure_runtime_dirs  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="DR Vision AI backend")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", 5050)))
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--gunicorn", action="store_true", help="Run under gunicorn (production)")
    args = parser.parse_args()

    ensure_directories()
    ensure_runtime_dirs(
        [Config.UPLOAD_FOLDER, Config.GRADCAM_FOLDER,
         Config.ENHANCED_FOLDER, Config.REPORT_FOLDER]
    )
    ensure_model(Config.MODEL_PATH, os.getenv("MODEL_URL"))

    app = create_app()
    app.config["TESTING"] = args.debug

    # Warn if the model file is missing — the app will start but prediction
    # endpoints will return an error until the model is provided.
    if not Config.MODEL_PATH.exists():
        print(
            f"[WARNING] Model file not found at {Config.MODEL_PATH}. "
            f"The server will start but AI prediction endpoints will return "
            f"an error until the model is provided.",
            file=sys.stderr,
        )

    if args.gunicorn or os.getenv("FLASK_ENV", "").lower() == "production":
        import subprocess

        workers = int(os.getenv("GUNICORN_WORKERS", "2"))
        timeout = int(os.getenv("GUNICORN_TIMEOUT", "120"))
        cmd = [
            "python", "-m", "gunicorn",
            "--bind", f"{args.host}:{args.port}",
            "--workers", str(workers),
            "--timeout", str(timeout),
            "--worker-class", "sync",
            "app:create_app",
        ]
        print(f"[run] Starting gunicorn: {' '.join(cmd)}")
        subprocess.run(cmd, cwd=BACKEND_DIR, check=True)
        return 0

    print(f"[run] DR Vision AI backend starting on http://{args.host}:{args.port}")
    print(f"[run] Upload folder: {Config.UPLOAD_FOLDER}")
    print(f"[run] Grad-CAM folder: {Config.GRADCAM_FOLDER}")
    print(f"[run] Report folder: {Config.REPORT_FOLDER}")
    print(f"[run] Model: {Config.MODEL_PATH} (exists={Config.MODEL_PATH.exists()})")
    app.run(host=args.host, port=args.port, debug=args.debug, use_reloader=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
