"""Pytest configuration for the DR Vision AI backend.

Why this file exists
--------------------
The test suite creates and deletes patients, screenings, predictions, reports
and doctor reviews. Those fixtures must never touch the development database
or the development upload/Grad-CAM/report folders.

``app.config`` reads ``DB_PATH`` / ``UPLOAD_FOLDER`` / ``GRADCAM_FOLDER`` /
``ENHANCED_FOLDER`` / ``REPORT_FOLDER`` from the environment **at import time**,
so the environment has to be prepared before anything imports ``app``. The only
import point pytest guarantees to run before the test modules is this
``conftest.py`` — module level code inside a test file is too late, because
pytest may import another test module (and therefore ``app.config``) first.

A guard at the bottom of this file fails the run loudly if the isolation ever
regresses, instead of silently deleting the development data.
"""
import os
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

# Throwaway location for everything the tests may write to.
_TEST_ROOT = Path(tempfile.mkdtemp(prefix="drvisionai_tests_"))

os.environ["DB_PATH"] = str(_TEST_ROOT / "test.db")
os.environ["UPLOAD_FOLDER"] = str(_TEST_ROOT / "uploads")
os.environ["GRADCAM_FOLDER"] = str(_TEST_ROOT / "gradcam")
os.environ["ENHANCED_FOLDER"] = str(_TEST_ROOT / "enhanced")
os.environ["REPORT_FOLDER"] = str(_TEST_ROOT / "reports")
os.environ.setdefault("FLASK_ENV", "development")

# ``/api/auth/login`` has an in-memory per-IP rate limiter (10 attempts per
# 5 minutes by default). Every test module logs in through a fixture, so the
# shared counter would eventually block perfectly valid test logins when the
# whole suite runs in one process. The limit is raised for the test process
# only — the production default in app/config.py is unchanged.
os.environ["RATE_LIMIT_LOGIN"] = "10000"


@pytest.fixture(autouse=True)
def _reset_login_rate_limiter():
    """Clear the in-memory login attempt counter between tests.

    Keeps one test's logins from consuming another test's budget.
    """
    from app.api import auth as auth_api

    auth_api._LOGIN_ATTEMPTS.clear()
    yield
    auth_api._LOGIN_ATTEMPTS.clear()


def _assert_isolated():
    """Fail fast if the resolved paths still point at the development data."""
    from app.config import Config

    dev = (BACKEND.parent / "data").resolve()
    checks = {
        "DB_PATH": Path(Config.DB_PATH).resolve(),
        "UPLOAD_FOLDER": Path(Config.UPLOAD_FOLDER).resolve(),
        "GRADCAM_FOLDER": Path(Config.GRADCAM_FOLDER).resolve(),
        "ENHANCED_FOLDER": Path(Config.ENHANCED_FOLDER).resolve(),
        "REPORT_FOLDER": Path(Config.REPORT_FOLDER).resolve(),
    }
    offenders = {
        name: str(path)
        for name, path in checks.items()
        if dev in path.parents or path.parent == dev
    }
    if offenders:
        raise RuntimeError(
            "Pytest is NOT isolated from the development data. "
            f"Refusing to run — it would delete real records. Offending paths: {offenders}"
        )


_assert_isolated()
