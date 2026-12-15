# API reference

Base URL (development): `http://127.0.0.1:5050`

All responses are JSON in a common envelope:

```json
{
  "code": "OK",
  "message": "Optional human-readable message",
  "data": { },
  "details": { }
}
```

Error responses use an HTTP 4xx/5xx status and a machine-readable `code`:

| Code | Meaning |
| --- | --- |
| `VALIDATION_ERROR` | Missing/invalid input; `details.errors` lists messages |
| `UNAUTHORIZED` | Missing/expired/invalid token |
| `AUTH_FAILED` | Wrong email or password |
| `FORBIDDEN` | Authenticated but the role/ownership does not allow it |
| `NOT_FOUND` | Resource does not exist |
| `CONFLICT` | Delete refused because dependent records exist |
| `FILE_TOO_LARGE` | Upload exceeds `MAX_CONTENT_LENGTH` |
| `EMAIL_FAILED` | SMTP is not configured or delivery failed (honest failure) |
| `MODEL_UNAVAILABLE` | Checkpoint missing/unloadable — no prediction is fabricated |
| `SCREENING_FAILED` | Inference pipeline failed |
| `REPORT_FAILED` | PDF generation failed |
| `RATE_LIMITED` | Too many login attempts (HTTP 429) |

---

## Authentication

Send the JWT in every protected request:

```
Authorization: Bearer <token>
```

Tokens are HS256, expire after `TOKEN_EXPIRY_HOURS` (default 24 h), and carry
the user id and role. There is no server-side session; see
`docs/LIMITATIONS.md`.

### `POST /api/auth/login`

```json
{ "email": "admin@drvisionai.local", "password": "ChangeMe-2026" }
```

`200` → `data: { user, token, tokenType: "Bearer", expiresInHours }`.

### `GET /api/auth/me`

Returns the current active user (with email).

### `POST /api/auth/logout`

Stateless acknowledgement (`200`); the client discards the token.

### `POST /api/auth/change-password`

```json
{ "currentPassword": "old", "newPassword": "NewPass-2026", "confirmPassword": "NewPass-2026" }
```

Requires the current password. New password: ≥ 8 characters, upper, lower and
a digit.

### `POST /api/auth/bootstrap-admin`

First-run helper. Creates an admin only when the email is unused. Prefer
`python -m app.scripts.seed_data` for local setup.

---

## Roles

| Role | Capabilities |
| --- | --- |
| `admin` | Everything: users, audit, settings, health, reviews, reports |
| `doctor` | Own patients, screenings, reviews, reports; cannot manage users |
| `staff` | Register patients, upload/screen, explain results, record referrals, generate/download reports; **cannot diagnose** |

Doctors only see patients where `Patient.doctor_id == their id`. Staff and
admins see the clinic-wide list. Doctor ownership is enforced on patient,
screening, report and static-asset access.

---

## Health

### `GET /api/health`

Public. `{"app": "DR VISION AI", "status": "ok"}`.

---

## Patients

### `GET /api/patients`

Query params: `search`, `gender`, `doctorId`, `sort` (`created_at.desc`,
`age.asc`, `patient_id.asc`), `page`, `perPage` (max 100).

`data: { items, page, perPage, total, pages }`. Each item includes
`screeningsCount`.

### `POST /api/patients`

```json
{
  "name": "Asha Rao",
  "age": 54,
  "gender": "Female",
  "phone": "9876543210",
  "email": "asha@example.com",
  "address": "Village Road",
  "doctorId": 3
}
```

Only `name` is required. A doctor creating a patient without `doctorId` becomes
the owning doctor automatically. Duplicate name/phone combinations are
rejected.

### `GET /api/patients/{id}`

Patient detail. Doctors are restricted to their own patients.

### `PUT /api/patients/{id}`

Same fields as create. Staff/doctor/admin.

### `DELETE /api/patients/{id}`

Admin only. Refused (`409 CONFLICT`) when the patient has screenings.

### `GET /api/patients/doctors`

Active doctors/admins for assignment: `{ items: [{ id, name, role }] }`.

### `GET /api/patients/{id}/screenings`

`{ items, patientId, patientName }` ordered newest first.

---

## Screenings

### `POST /api/screenings/upload`

`multipart/form-data`:

- `patientId` — internal patient id
- `file` — JPEG/JPG/PNG, ≤ 16 MB

Returns:

```json
{
  "fileName": "p12_retina_20261125_101500.jpg",
  "originalFilename": "retina.jpg",
  "imageUrl": "/static/uploads/p12_retina_20261125_101500.jpg",
  "imagePath": "p12_retina_20261125_101500.jpg",
  "width": 4288,
  "height": 2848,
  "sizeBytes": 234390
}
```

The image is decoded with OpenCV before being accepted. The URL requires the
bearer token.

### `POST /api/screenings/start`

```json
{
  "patientId": 12,
  "imagePath": "p12_retina_20261125_101500.jpg",
  "width": 4288,
  "height": 2848,
  "runAI": true
}
```

`imagePath` may be omitted to auto-select the patient's most recent upload.
With `runAI: true` (default) the real model + Grad-CAM run synchronously and the
response includes `prediction`. With `runAI: false` only the screening record
is created.

`201` → screening object plus:

```json
{
  "prediction": {
    "id": 7,
    "predictedClass": 2,
    "classLabel": "Moderate NPDR",
    "confidence": 0.71,
    "probabilities": [0.02, 0.08, 0.71, 0.14, 0.05],
    "imageQualityStatus": "good",
    "qualityScore": 143.2,
    "modelVersion": "dr-lightweight-cnn-v1",
    "modelArch": "dr-lightweight-cnn-v1",
    "device": "cpu",
    "inferenceTimeMs": 412.7,
    "createdAt": "..."
  }
}
```

If the checkpoint is missing, returns `503 MODEL_UNAVAILABLE` with a clear
message; no random result is produced.

### `GET /api/screenings/list`

Query: `patientId`, `reviewStatus` (`pending`, `confirmed`, `rejected`).
Doctors are scoped to their own patients.

### `GET /api/screenings/{id}`

Includes `patientName`, `patientCode`, `imageUrl`, `gradcamPath`, `hasGradcam`,
`prediction` summary, `reviews` and review status.

### `GET /api/screenings/{id}/prediction`

Full prediction with the five-class probability vector.

### `POST /api/screenings/{id}/review`

Admin/doctor only:

```json
{
  "status": "confirmed",
  "observations": "Moderate NPDR; refer to retina clinic.",
  "referralInitiated": true
}
```

`status` is `confirmed` or `rejected`. The screening's `reviewStatus` and
`reviewedAt` are updated.

### `POST /api/screenings/{id}/referral`

Admin/doctor/staff. Marks `referralInitiated` and records the referral date.
Staff can record a referral but cannot review/diagnose.

---

## Reports

### `POST /api/reports/generate`

```json
{ "screeningId": 7 }
```

`201` → report object with `reportId`, `fileName`, `fileSize`, `downloadUrl`,
`previewUrl`. The PDF is built with ReportLab and includes the original image,
Grad-CAM, probability table, image quality, model info, latest doctor review and
the medical disclaimer.

### `GET /api/reports/list`

Query: `patientId`. Doctors are scoped to their own patients.

### `GET /api/reports/{id}/download`

Returns the actual generated PDF (`application/pdf`, attachment). Auth required.

### `GET /api/reports/{id}/preview`

Same file, inline for the browser PDF viewer.

### `POST /api/reports/{id}/email`

```json
{ "recipient": "patient@example.com" }
```

On success: `200` with `code: "OK"` and delivery details.

If SMTP is not configured (the default), the response is an honest failure:

```json
{
  "code": "EMAIL_FAILED",
  "message": "Email is not configured: MAIL_USERNAME/MAIL_PASSWORD are missing ...",
  "data": { "status": "failed", "emailLogId": 3, "log": { ... } }
}
```

HTTP status is `400`. The app never pretends an email was sent.

### `GET /api/reports/email-logs`

Admin/staff. Query: `status` (`sent`/`failed`). Returns the latest 100 attempts.

---

## Admin

All `/api/admin/*` routes except `dashboard`, `model-info` and `health` are
admin-only.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/admin/dashboard` | Totals, 6-month trend, DR distribution, recent screenings/patients/activity |
| GET | `/api/admin/users` | List users (with email) |
| POST | `/api/admin/users` | Create user: `{name, email, role, password}` |
| PUT | `/api/admin/users/{id}` | Update `{name, role, isActive}` |
| POST | `/api/admin/users/{id}/deactivate` | Soft-disable a user |
| POST | `/api/admin/users/{id}/reset-password` | Set a temporary password `{newPassword}` (admin reset) |
| GET | `/api/admin/activity` | Audit trail (`limit`, max 500) |
| GET | `/api/admin/model-info` | Architecture, input size, classes, checkpoint path/existence |
| GET | `/api/admin/settings` | Mail server/username, `mailPasswordConfigured` (never the password) |
| GET | `/api/admin/health` | DB + model checks |

---

## Protected static assets

These routes require `Authorization: Bearer <token>`:

- `GET /static/uploads/{filename}`
- `GET /static/gradcam/{filename}`
- `GET /static/reports/{filename}`

Doctors receive `403` for assets belonging to another doctor's patient.
Path traversal is rejected.

---

## Example: full screening flow with curl

```bash
BASE=http://127.0.0.1:5050

TOKEN=$(curl -s -X POST $BASE/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@drvisionai.local","password":"ChangeMe-2026"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['data']['token'])")

PATIENT=$(curl -s -X POST $BASE/api/patients \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"name":"Demo Patient","age":54,"gender":"Male"}' \
  | python -c "import sys,json; print(json.load(sys.stdin)['data']['id'])")

UP=$(curl -s -X POST $BASE/api/screenings/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "patientId=$PATIENT" -F "file=@retina.jpg")

# Use the returned imagePath/width/height in /screenings/start
```
