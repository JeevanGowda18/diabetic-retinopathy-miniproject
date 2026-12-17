"""DR Vision AI backend entry point — delegates to backend/run.py."""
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
    print(f"[root run] Starting backend from {BACKEND_DIR}: {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=BACKEND_DIR).returncode


if __name__ == "__main__":
    raise SystemExit(main())
