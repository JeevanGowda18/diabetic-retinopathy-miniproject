"""Security helpers: password hashing, validation, secure file handling."""
import base64
import hashlib
import hmac
import os
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from werkzeug.utils import secure_filename

from app.config import Config

_argon2 = PasswordHasher()

MAX_NAME_LENGTH = 200
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?\d{7,15}$")


def hash_password(password: str) -> str:
    """Hash a password using argon2id."""
    return _argon2.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a password against its hash."""
    try:
        _argon2.verify(password_hash, password)
        return True
    except (VerifyMismatchError, TypeError, ValueError):
        return False


def generate_token(nbytes: int = 32) -> str:
    """Generate a URL-safe random token."""
    return base64.urlsafe_b64encode(os.urandom(nbytes)).decode().rstrip("=")


def hash_token(token: str) -> str:
    """Hash a token for secure storage in the DB."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def constant_time_compare(a: str, b: str) -> bool:
    return hmac.compare_digest(a, b)


def validate_password(password: str, min_length: int | None = None) -> tuple[bool, str]:
    min_length = min_length or Config.PASSWORD_MIN_LENGTH
    if not isinstance(password, str) or not (6 <= len(password) <= 128):
        return False, f"Password must be between 6 and 128 characters long."
    if len(password) < min_length:
        return False, f"Password must be at least {min_length} characters long."
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter."
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter."
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one digit."
    return True, "ok"


def validate_email(email: str) -> bool:
    if not isinstance(email, str):
        return False
    email = email.strip().lower()
    return bool(EMAIL_RE.match(email)) and len(email) <= 255


def normalize_email(email: str) -> str:
    return email.strip().lower() if isinstance(email, str) else email


def sanitize_string(value: str, max_length: int = MAX_NAME_LENGTH, allow_newlines: bool = False) -> str:
    """Sanitize a free-text input: strip control chars and limit length."""
    if not isinstance(value, str):
        value = str(value or "")
    # Remove non-printable control characters
    value = "".join(ch for ch in value if ch.isprintable() or (allow_newlines and ch in "\n\r\t"))
    return value[:max_length].strip()


def validate_name(name: str) -> bool:
    cleaned = sanitize_string(name, 100)
    return bool(cleaned) and not any(ch in "<>{}[]&#;" for ch in cleaned)


def secure_file_name(original_name: str) -> str:
    """Secure filename generation — never trust client-provided names."""
    name = Path(str(original_name or "")).name
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii")
    return secure_filename(name)[:200] or "upload"


def is_safe_upload_extension(filename: str) -> bool:
    allowed = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif"}
    return Path(filename).suffix.lower() in allowed


def generate_unique_filename(folder: Path, original_name: str) -> tuple[str, str]:
    """Generate a unique, safe filename; returns (stored_name, display_name)."""
    safe = secure_file_name(original_name) or "image"
    stem = Path(safe).stem or "image"
    suffix = Path(safe).suffix.lower() or ".png"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    unique = f"{stem}_{timestamp}{suffix}"
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / unique
    i = 1
    while path.exists():
        path = folder / f"{stem}_{timestamp}_{i}{suffix}"
        i += 1
    return str(path.name), safe


def validate_file_size(content_length: int, max_mb: float = 16) -> bool:
    return content_length <= Config.MAX_CONTENT_LENGTH if Config.MAX_CONTENT_LENGTH else content_length <= max_mb * 1024 * 1024


def generate_id(prefix: str, pad: int = 4) -> str:
    """Generate an application-wide unique ID like DRV-P0001."""
    unique = base64.urlsafe_b64encode(os.urandom(8)).decode().rstrip("=")[:6].upper()
    return f"DRV-{prefix}{unique}"
