"""Environment configuration for DR Vision AI backend."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)

_TRUE = {"true", "1", "yes", "y", "on"}


def _bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key, str(default)).strip().lower()
    return val in _TRUE


def _path_env(key: str, default: Path) -> Path:
    """Read a path from the environment, resolving relative paths against backend/."""
    raw = os.getenv(key)
    if not raw:
        return Path(default)
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = (BASE_DIR / p).resolve()
    return p


class Config:
    """Base configuration."""

    # Directories — data lives inside backend/ so it is self-contained on
    # deployment platforms (Render, etc.) where the repo root may not contain
    # a sibling data/ directory. Can be overridden via the DATA_DIR env var.
    BASE_DIR = BASE_DIR
    DATA_DIR = _path_env("DATA_DIR", BASE_DIR / "data")
    UPLOAD_FOLDER = _path_env("UPLOAD_FOLDER", DATA_DIR / "uploads")
    GRADCAM_FOLDER = _path_env("GRADCAM_FOLDER", DATA_DIR / "gradcam")
    # Display-only enhanced (CLAHE + denoise) retinal previews for the doctor
    # review workspace. Never used for grading or inference.
    ENHANCED_FOLDER = _path_env("ENHANCED_FOLDER", DATA_DIR / "enhanced")
    REPORT_FOLDER = _path_env("REPORT_FOLDER", DATA_DIR / "reports")
    MODEL_PATH = _path_env("MODEL_PATH", DATA_DIR / "model" / "dr_vision_ai_model.pth")
    MODEL_WEIGHTS_PATH = _path_env("MODEL_WEIGHTS_PATH", DATA_DIR / "model" / "dr_vision_ai_model.pth")
    MODEL_METRICS_PATH = _path_env("MODEL_METRICS_PATH", DATA_DIR / "model" / "evaluation_report.json")
    DB_PATH = _path_env("DB_PATH", DATA_DIR / "dr_vision_ai.db")

    # Flask
    SECRET_KEY = os.getenv("APP_SECRET_KEY", "dev-secret-key-change-me")
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 16 * 1024 * 1024))
    WTF_CSRF_ENABLED = _bool("WTF_CSRF_ENABLED", True)

    # SQLAlchemy
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Email
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = _bool("MAIL_USE_TLS", True)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "helloeyediognatics@gmail.com")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "helloeyediognatics@gmail.com")
    MAIL_STARTTLS = _bool("MAIL_STARTTLS", True)
    MAIL_SSL = _bool("MAIL_SSL", False)

    # Remote synchronization (optional). Empty by default: this deployment is
    # local-first and records are NEVER marked synced unless a real remote
    # endpoint accepts them.
    SYNC_REMOTE_URL = os.getenv("SYNC_REMOTE_URL", "").strip().rstrip("/")
    SYNC_TIMEOUT_SECONDS = int(os.getenv("SYNC_TIMEOUT_SECONDS", 10))

    # Security
    TOKEN_EXPIRY_HOURS = int(os.getenv("TOKEN_EXPIRY_HOURS", 24))
    PASSWORD_MIN_LENGTH = int(os.getenv("PASSWORD_MIN_LENGTH", 8))
    RATE_LIMIT_LOGIN = int(os.getenv("RATE_LIMIT_LOGIN", 10))

    # Onboarding
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@drvisionai.local")
    DEFAULT_STAFF_PASSWORD = os.getenv("DEFAULT_STAFF_PASSWORD", "ChangeMe-2026")

    # AI / model
    MODEL_INPUT_SIZE = int(os.getenv("MODEL_INPUT_SIZE", 384))
    MODEL_CHANNELS = int(os.getenv("MODEL_CHANNELS", 3))
    MODEL_ARCH = os.getenv("MODEL_ARCH", "dr-lightweight-cnn-v1")
    DEFAULT_DEVICE = os.getenv("DEVICE", "cpu")
    NUM_CLASSES = 5

    # Deployment
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
    SERVER_NAME = os.getenv("SERVER_NAME")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

    @staticmethod
    def allowed_frontend_origins():
        origins = {Config.FRONTEND_URL, "http://localhost:5173", "http://localhost:3000"}
        return {o for o in origins if o}


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{Config.DB_PATH}"


class ProductionConfig(Config):
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{Config.DB_PATH}"


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "default": DevelopmentConfig,
}


def get_config():
    return config_by_name[os.getenv("FLASK_ENV", "development").lower()]


def ensure_directories():
    """Create all directories required by the app."""
    for path in [Config.DATA_DIR, Config.UPLOAD_FOLDER, Config.GRADCAM_FOLDER,
                 Config.ENHANCED_FOLDER, Config.REPORT_FOLDER]:
        Path(path).mkdir(parents=True, exist_ok=True)


# Convenience for entry points
ENSURE_DIRS = ensure_directories
