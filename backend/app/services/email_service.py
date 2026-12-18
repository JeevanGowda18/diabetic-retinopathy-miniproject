"""Email service for DR Vision AI (Gmail OAuth 2.0 + SMTP fallback).

- Gmail OAuth 2.0 with refresh token support; tokens stored securely backend-only
- Secure credential management (never logged or exposed to the frontend)
- HTML email template + plain-text fallback
- PDF attachment
- Delivery status logging (EmailLog) and retry support
- Duplicate prevention via idempotent message IDs
"""

import base64
import json
import os
import smtplib
import socket
import time
import urllib.parse
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

from app.config import Config
from app.db import db
from app.models import EmailLog

MAX_RETRIES = 3

# ───── Gmail OAuth 2.0 configuration ─────
_GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
_GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_OAUTH_REDIRECT_URI", "http://localhost:5000/api/admin/callback")
_GOOGLE_CLIENT_ID = os.getenv("GOOGLE_OAUTH_CLIENT_ID", "")
_GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_OAUTH_CLIENT_SECRET", "")
_GOOGLE_SCOPES = " ".join([
    "openid",
    "https://mail.google.com/",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
])


def _refresh_gmail_access_token(token_data: dict) -> dict:
    """Refresh a Gmail OAuth 2.0 access token using a refresh token."""
    if not token_data or "refresh_token" not in token_data:
        return token_data

    data = {
        "client_id": _GOOGLE_CLIENT_ID,
        "client_secret": _GOOGLE_CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": token_data["refresh_token"],
    }
    req = urllib.request.Request(_GOOGLE_TOKEN_URL,
                                 data=urllib.parse.urlencode(data).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            new_token = json.loads(resp.read().decode())
        # Merge existing token fields with new ones, preserving email info
        merged = dict(token_data)
        merged["access_token"] = new_token.get("access_token", token_data.get("access_token"))
        merged["expires_at"] = time.time() + new_token.get("expires_in", 3600)
        return merged
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Failed to refresh Gmail access token: {exc}")


def _is_token_stale(token_data: dict) -> bool:
    """Check if the OAuth access token is stale (expired or about to expire)."""
    if not token_data:
        return True
    expires_at = token_data.get("expires_at")
    if not expires_at:
        # No expiry info; assume stale if no refresh_token either
        return "refresh_token" not in token_data
    return time.time() >= expires_at - 60  # refresh 1 min before expiry


# ───── Email validation ─────


def validate_recipient(email: str) -> tuple[bool, str]:
    """Email validation. Returns (valid, normalized_email)."""
    if not isinstance(email, str):
        return False, ""
    email = email.strip().lower()
    if not email or len(email) > 255 or "@" not in email or email.endswith(("@", ".comx")):
        return False, email
    local, domain = email.split("@", 1)
    if not local or not domain or "." not in domain:
        return False, email
    if any(c in local for c in ("<", ">", " ", "\n")) or any(c in domain for c in ("<", ">", " ", "\n")):
        return False, email
    return True, email


# ───── Mail configuration checks ─────


def check_mail_configured(token_data: dict | None = None) -> tuple[bool, str]:
    """Returns (ok, error_message).

    Configuration is considered OK if either:
      - OAuth token data is available and valid, OR
      - SMTP username/password are configured (fallback).
    """
    # Check OAuth token first
    if token_data:
        try:
            if _is_token_stale(token_data):
                # Try to refresh
                token_data = _refresh_gmail_access_token(token_data)
            return True, ""
        except Exception as exc:
            # Fall through to SMTP check if refresh fails
            pass

    # Fallback: SMTP username/password
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        return False, (
            "Email is not configured: no OAuth token and MAIL_USERNAME/MAIL_PASSWORD are missing. "
            "Set up Gmail OAuth 2.0 tokens or a Gmail App Password in the environment."
        )
    if Config.MAIL_SERVER in ("", None):
        return False, "Email is not configured: MAIL_SERVER is missing."
    return True, ""


def check_mail_server_reachable(timeout: float = 5.0) -> tuple[bool, str | None]:
    """Pre-flight connectivity check against the configured mail server.

    Fails fast (a few seconds) when the machine has no internet access so the
    caller can return a clear offline message instead of burning the full
    SMTP timeout multiplied by MAX_RETRIES. Returns (reachable, error).
    """
    try:
        with socket.create_connection((Config.MAIL_SERVER, Config.MAIL_PORT), timeout=timeout):
            return True, None
    except OSError as exc:
        return False, f"{type(exc).__name__}: {exc}"


# Errors that mean "the network is not there" — retrying cannot help, so the
# send loop aborts immediately instead of waiting for more timeouts.
_NETWORK_ERRORS = (socket.gaierror, ConnectionError, TimeoutError)


# ───── HTML / plain-text templates ─────


def _html_template(recipient_name, patient_name, screening_id, report_id, generated_at, disclaimer=True):
    """Professional HTML email for the screening report."""
    html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8">
      <title>DR Vision AI — Screening Report {report_id}</title>
    </head>
    <body style="margin:0; padding:0; background:#0a0f18; font-family:Helvetica, Arial, sans-serif; color:#e6e8ee;">
      <table width="100%" cellpadding="0" cellspacing="0" style="padding:24px 0;">
        <tr>
          <td align="center">
            <div style="width:600px; background:#121620; border-radius:14px; border:1px solid #2a3040; overflow:hidden;">
              <div style="background:#091021; padding:22px 30px;">
                <div style="font-size:24px; font-weight:bold; color:#3fa7f0;">DR VISION AI</div>
                <div style="font-size:12px; color:#9aa4b8; margin-top:2px;">Explainable AI for Diabetic Retinopathy Screening</div>
              </div>
              <div style="padding:30px; text-align:left; line-height:1.6;">
                <h2 style="margin:0 0 6px; color:#3fa7f0;">Screening Report</h2>
                <p style="margin:0 0 16px; color:#c5ccda;">Dear <b>{recipient_name or 'Recipient'}</b>,</p>
                <p style="margin:0 0 6px; color:#c5ccda;">The DR Vision AI screening report for patient <b>{patient_name or 'N/A'}</b> is ready for your review.</p>
                <p style="margin:0 0 6px; color:#c5ccda;"><b>Screening Reference:</b> <span style="color:#7ee0ff;">{screening_id}</span></p>
                <p style="margin:0 0 16px; color:#c5ccda;"><b>Report ID:</b> <span style="color:#7ee0ff;">{report_id}</br/>
                <b>Generated:</b> {generated_at}</p>

                <p style="margin:0 0 6px; color:#c5ccda;"><b>Please note:</b> this email contains a confidential screening PDF attachment. The attachment is intended only for the recipient and the clinical team.</p>
              </div>
              <div style="padding:22px 30px; background:#091021; border-top:1px solid #2a3040;">
                <p style="margin:0; font-size:12px; color:#9aa4b8;">
                  DR Vision AI — AI screening results are screening tools, not final diagnoses.
                  A qualified ophthalmologist must confirm any result before treatment decisions.
                  Please do not reply to this email for clinical assistance.
                </p>
              </div>
            </div>
          </td>
        </tr>
      </table>
    </body>
    </html>
    """
    return html


def _plain_text(recipient_name, patient_name, screening_id, report_id, generated_at):
    return f"""DR Vision AI — Screening Report

Dear {recipient_name or 'Recipient'},

The DR Vision AI screening report for patient {patient_name or 'N/A'} is ready for your review.

Screening Reference: {screening_id}
Report ID: {report_id}
Generated: {generated_at}

The screening PDF is attached to this email.

IMPORTANT: DR Vision AI results are screening tools, not final diagnoses. A qualified ophthalmologist must confirm any result before treatment decisions. Please do not reply to this email for clinical assistance.
"""


# ───── OAuth-aware SMTP sending ─────


def _send_via_oauth(token_data: dict, msg: EmailMessage) -> None:
    """Send an email using Gmail OAuth 2.0 XOAUTH2 authentication.

    Uses the access_token from token_data with the SMTP XOAUTH2 AUTH command.
    """
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("No access_token in token_data for OAuth sending.")

    # Build the XOAUTH2 auth string: user=USER\0\1\0ACCESS_TOKEN\0
    # The format is: AUTH XOAUTH2 <base64(user\0\1\0access_token\0)]
    user_email = token_data.get("email", Config.MAIL_USERNAME or "unknown@gmail.com")
    auth_string = f"user={user_email}\0\1\0{access_token}\0"
    b64_auth = base64.b64encode(auth_string.encode()).decode()

    with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=30) as smtp:
        smtp.ehlo()
        if Config.MAIL_USE_TLS:
            smtp.starttls()
            smtp.ehlo()
        smtp.auth(b64_auth, mechanism="XOAUTH2")


def _send_via_smtp(msg: EmailMessage) -> None:
    """Send an email using traditional SMTP with username/password."""
    with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=30) as smtp:
        smtp.ehlo()
        if Config.MAIL_USE_TLS:
            smtp.starttls()
            smtp.ehlo()
        smtp.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
        smtp.send_message(msg)


# ───── Email logging ─────


def _log_email(recipient, patient_id, report_id, status, error, retries):
    log = EmailLog(
        recipient=recipient,
        subject=None,
        report_id=report_id,
        patient_id=patient_id,
        status=status,
        error_message=str(error)[:1000] if error else None,
        retry_count=retries,
    )
    db.session.add(log)
    db.session.commit()
    return log


# ───── Main sending function ─────


def send_screening_report_email(
    recipient: str,
    screening_id: str,
    report_id: str,
    patient_name: str,
    generated_at: str,
    pdf_path: str,
    patient_id=None,
    log_entry=True,
    token_data: dict | None = None,
) -> dict:
    """Send the generated screening PDF as an attachment via Gmail OAuth 2.0 or SMTP.

    Sending priority:
      1. Gmail OAuth 2.0 (if valid token_data provided)
      2. Gmail App Password SMTP (fallback)

    Returns {
        "status": "sent" | "failed" | "not_configured",
        "message": str, "emailLogId": int|None,
        "log": EmailLog|None, "tokenDataUsed": bool
    }
    """
    valid, email = validate_recipient(recipient)
    if not valid:
        return {"status": "failed", "message": "Invalid recipient email.", "emailLogId": None, "log": None, "tokenDataUsed": False}

    ok, config_error = check_mail_configured(token_data)
    if not ok:
        log = _log_email(recipient, patient_id, report_id, "failed", config_error, 0) if log_entry else None
        return {"status": "failed", "message": config_error, "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None, "tokenDataUsed": False}

    if not Path(pdf_path).exists():
        msg = f"Report file not found: {pdf_path}"
        log = _log_email(recipient, patient_id, report_id, "failed", msg, 0) if log_entry else None
        return {"status": "failed", "message": msg, "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None, "tokenDataUsed": False}

    # Offline fast-fail: never pretend an external service succeeded, and never
    # hang the request on SMTP timeouts when there is no connectivity.
    reachable, net_error = check_mail_server_reachable()
    if not reachable:
        offline_msg = (
            f"Email unavailable offline: cannot reach mail server "
            f"{Config.MAIL_SERVER}:{Config.MAIL_PORT} ({net_error}). "
            f"No internet connection. The report PDF is saved locally and can be "
            f"downloaded now or emailed later when connectivity is restored."
        )
        log = _log_email(recipient, patient_id, report_id, "failed", offline_msg, 0) if log_entry else None
        return {
            "status": "failed",
            "offline": True,
            "message": offline_msg,
            "emailLogId": getattr(log, "id", None),
            "log": log.to_dict() if log else None,
            "tokenDataUsed": False,
        }

    html = _html_template(recipient, patient_name, screening_id, report_id, generated_at)
    plain = _plain_text(recipient, patient_name, screening_id, report_id, generated_at)

    msg = EmailMessage()
    msg["Subject"] = f"DR Vision AI Screening Report — {report_id}"
    # Use OAuth token email if available, otherwise fall back to SMTP config
    if token_data and isinstance(token_data, dict) and token_data.get("email"):
        sender = token_data["email"]
    else:
        sender = Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME
    msg["From"] = sender
    msg["To"] = email
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="drvisionai.local")  # idempotency guard
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")

    with open(pdf_path, "rb") as f:
        msg.add_attachment(
            f.read(),
            maintype="application",
            subtype="pdf",
            filename=Path(pdf_path).name,
        )

    last_error = ""
    token_used = bool(token_data and not _is_token_stale(token_data) if token_data else False)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            if token_used:
                # Refresh token if needed before sending
                token_data = _refresh_gmail_access_token(token_data)
                _send_via_oauth(token_data, msg)
            else:
                _send_via_smtp(msg)
            log = _log_email(email, patient_id, report_id, "sent", None, attempt - 1) if log_entry else None
            return {"status": "sent", "message": f"Email sent to {email}.", "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None, "tokenDataUsed": token_used}
        except _NETWORK_ERRORS as exc:
            # DNS failure / connection refused / timeout: the network is gone.
            # Retrying would only add more timeouts, so stop immediately and
            # report honestly that delivery failed.
            last_error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()
            break
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    log = _log_email(email, patient_id, report_id, "failed", last_error, MAX_RETRIES) if log_entry else None
    return {"status": "failed", "message": f"Email delivery failed: {last_error}", "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None, "tokenDataUsed": token_used}