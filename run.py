"""Entry point for Render deployment.

Delegates to backend/run.py so the app can be started from the repo root.
"""
import os
import subprocess
import sys

BACKEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")


def main():
    cmd = [
        sys.executable, "run.py",
        "--host", os.getenv("HOST", "0.0.0.0"),
        "--port", os.getenv("PORT", "5050"),
    ]
    if os.getenv("FLASK_ENV", "").lower() == "production" or os.getenv("USE_GUNICORN", "true").lower() == "true":
        cmd.insert(2, "--gunicorn")

    print(f"[root run] Starting backend from {BACKEND_DIR}: {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=BACKEND_DIR).returncode


if __name__ == "__main__":
    raise SystemExit(main())
