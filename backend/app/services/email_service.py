"""Email service for DR Vision AI (Gmail SMTP).

- Secure credential management (App Password required; never logged or
  exposed to the frontend).
- HTML email template + plain-text fallback.
- PDF attachment.
- Delivery status logging (EmailLog) and retry support.
"""
import smtplib
import traceback
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path

from app.config import Config
from app.db import db
from app.models import EmailLog

MAX_RETRIES = 3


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


def check_mail_configured() -> tuple[bool, str]:
    """Returns (ok, error_message). Configuration is required before sending."""
    if not Config.MAIL_USERNAME or not Config.MAIL_PASSWORD:
        return False, (
            "Email is not configured: MAIL_USERNAME/MAIL_PASSWORD are missing in the environment. "
            "Set them in a .env file using a Gmail App Password."
        )
    if Config.MAIL_SERVER in ("", None):
        return False, "Email is not configured: MAIL_SERVER is missing."
    return True, ""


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
                <p style="margin:0 0 16px; color:#c5ccda;">Dear <b>{recipient_name or recipient_name or 'Recipient'}</b>,</p>

                <p style="margin:0 0 6px; color:#c5ccda;">The DR Vision AI screening report for patient <b>{patient_name or 'N/A'}</b> is ready for your review.</p>
                <p style="margin:0 0 6px; color:#c5ccda;"><b>Screening Reference:</b> <span style="color:#7ee0ff;">{screening_id}</span></p>
                <p style="margin:0 0 16px; color:#c5ccda;"><b>Report ID:</b> <span style="color:#7ee0ff;">{report_id}</span><br/>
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


def send_screening_report_email(
    recipient: str,
    screening_id: str,
    report_id: str,
    patient_name: str,
    generated_at: str,
    pdf_path: str,
    patient_id=None,
    log_entry=True,
) -> dict:
    """
    Send the generated screening PDF as an attachment via Gmail SMTP.

    Returns {
        "status": "sent" | "failed" | "not_configured",
        "message": str, "emailLogId": int|None,
        "log": EmailLog|None
    }
    """
    valid, email = validate_recipient(recipient)
    if not valid:
        return {"status": "failed", "message": "Invalid recipient email.", "emailLogId": None, "log": None}

    ok, config_error = check_mail_configured()
    if not ok:
        # Record the failure so admins can see it
        log = _log_email(recipient, patient_id, report_id, "failed", config_error, 0) if log_entry else None
        return {"status": "failed", "message": config_error, "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None}

    if not Path(pdf_path).exists():
        msg = f"Report file not found: {pdf_path}"
        log = _log_email(recipient, patient_id, report_id, "failed", msg, 0) if log_entry else None
        return {"status": "failed", "message": msg, "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None}

    html = _html_template(recipient, patient_name, screening_id, report_id, generated_at)
    plain = _plain_text(recipient, patient_name, screening_id, report_id, generated_at)

    msg = EmailMessage()
    msg["Subject"] = f"DR Vision AI Screening Report — {report_id}"
    msg["From"] = Config.MAIL_DEFAULT_SENDER or Config.MAIL_USERNAME
    msg["To"] = email
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="drvisionai.local")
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
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            with smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT, timeout=30) as smtp:
                smtp.ehlo()
                if Config.MAIL_USE_TLS:
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
                smtp.send_message(msg)
            log = _log_email(email, patient_id, report_id, "sent", None, attempt - 1) if log_entry else None
            return {"status": "sent", "message": f"Email sent to {email}.",
                    "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None}
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    log = _log_email(email, patient_id, report_id, "failed", last_error, MAX_RETRIES) if log_entry else None
    return {"status": "failed", "message": f"Email delivery failed: {last_error}",
            "emailLogId": getattr(log, "id", None), "log": log.to_dict() if log else None}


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
