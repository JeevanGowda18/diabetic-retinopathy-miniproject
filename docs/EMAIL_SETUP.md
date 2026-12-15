# Email setup (Gmail SMTP)

DR Vision AI sends the generated PDF report as an email attachment. Email is
**optional**: with no credentials the app fails honestly and records the
failure in `email_logs` — it never claims a message was sent.

The configured sender for this project is:

```
helloeyediognatics@gmail.com
```

You must supply that account's **Google App Password**. Never share it in chat,
commit it, or paste it into the frontend. It belongs only in
`backend/.env`, which is git-ignored.

---

## 1. Create a Gmail App Password

App Passwords require 2-Step Verification.

1. Sign in to the sender Google Account.
2. Go to **Google Account → Security**.
3. Enable **2-Step Verification** if it is not already on.
4. Open **App passwords** (Security → How you sign in to Google → App passwords).
5. Choose app **Mail** and device **Other** (e.g. “DR Vision AI server”).
6. Copy the 16-character password Google shows. It is displayed once.

Do **not** use the normal Google account password, and do not enable
“Less secure apps” (Google removed it).

---

## 2. Configure the backend

Edit `backend/.env`:

```dotenv
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=helloeyediognatics@gmail.com
MAIL_PASSWORD=abcd efgh ijkl mnop
MAIL_DEFAULT_SENDER=helloeyediognatics@gmail.com
```

Notes:

- `MAIL_USERNAME` and `MAIL_DEFAULT_SENDER` must be the same Gmail address
  unless the account is delegated.
- Spaces in the App Password are ignored by Google; you may paste it with or
  without spaces.
- Port `587` + `MAIL_USE_TLS=True` uses STARTTLS (recommended).
- Restart the backend after editing `.env`; configuration is read at startup.

Verify the server sees the password **without exposing it**:

```powershell
Invoke-RestMethod http://127.0.0.1:5050/api/admin/settings `
  -Headers @{ Authorization = "Bearer $TOKEN" }
```

`mailPasswordConfigured` should be `true`. The password itself is never
returned.

---

## 3. Send a report

1. Open a screening result in the UI.
2. Generate the PDF if needed.
3. Click **Send email**, enter a recipient, confirm.

Or via the API:

```bash
curl -X POST http://127.0.0.1:5050/api/reports/1/email \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"recipient":"patient@example.com"}'
```

Success:

```json
{ "code": "OK", "message": "Email sent to patient@example.com.", "data": { "status": "sent" } }
```

Honest failure when SMTP is not configured (HTTP 400):

```json
{
  "code": "EMAIL_FAILED",
  "message": "Email is not configured: MAIL_USERNAME/MAIL_PASSWORD are missing in the environment. Set them in a .env file using a Gmail App Password.",
  "data": { "status": "failed", "emailLogId": 4 }
}
```

Delivery attempts are visible in **Reports → Email logs** (admin) and via
`GET /api/reports/email-logs`.

---

## 4. Troubleshooting

| Error | Likely cause / fix |
| --- | --- |
| `SMTPAuthenticationError` / `535` | Wrong App Password, 2FA not enabled, or using the account password |
| `SMTPConnectError` / timeout | Network/firewall blocking outbound 587; try 465 with SSL (see below) |
| `Sender address rejected` | `MAIL_DEFAULT_SENDER` does not match the authenticated account |
| `Email is not configured` | `MAIL_PASSWORD` is empty; add the App Password and restart |
| Message goes to spam | Add SPF/DKIM for the domain; for Gmail, send from the same account and keep volume low |

Port 465 (implicit TLS) is not wired into the current service (it uses
`SMTP` + STARTTLS). If your network requires 465, set `MAIL_PORT=465` and adapt
`app/services/email_service.py` to use `smtplib.SMTP_SSL`. The default 587 path
is tested.

---

## 5. Security rules

- `.env` is git-ignored; never commit it.
- The frontend only ever sees `mailPasswordConfigured`, never the password.
- Do not log the password. The service logs SMTP exception types/messages only.
- Rotate the App Password immediately if it is exposed.
- Reports contain patient data: send only to intended recipients and follow
  your local privacy rules.
