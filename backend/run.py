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


def main():
    parser = argparse.ArgumentParser(description="DR Vision AI backend")
    parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", 5050)))
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--gunicorn", action="store_true", help="Run under gunicorn (production)")
    args = parser.parse_args()

    ensure_directories()
    app = create_app()
    app.config["TESTING"] = args.debug

    if args.gunicorn:
        import subprocess
        cmd = [
            "python", "-m", "gunicorn",
            "--bind", f"{args.host}:{args.port}",
            "--workers", os.getenv("GUNICORN_WORKERS", "1"),
            "--timeout", os.getenv("GUNICORN_TIMEOUT", "120"),
            "app:create_app",
        ]
        print("[run] Starting gunicorn:", " ".join(cmd))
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
