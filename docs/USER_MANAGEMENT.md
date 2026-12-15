# Users, roles and onboarding

DR Vision AI has three roles. The role decides what a person can do — not the UI.
Every restriction below is enforced by the backend, not just hidden in the
frontend.

| Role | Intended user | Can | Cannot |
| --- | --- | --- | --- |
| `admin` | Clinic lead / IT | Everything: manage users, audit activity, run screenings, review results, generate/email reports, view settings and health | — |
| `doctor` | Ophthalmologist / retina specialist | Register patients, run screenings, review/confirm or reject a result, add observations, initiate referrals, generate and email reports — **for their own patients only** | Manage users; see another doctor's patients, screenings, reports or images |
| `staff` | Screening assistant / healthcare staff | Register patients, upload and screen, explain results in EN/HI/KN, initiate a referral, generate and download reports | Diagnose, confirm or reject a result, prescribe, manage users |

The clinical safety rule is deliberate: **staff can move a patient through the
screening workflow but cannot turn an AI suggestion into a confirmed diagnosis.**
Only a doctor (or admin acting as the clinical reviewer) can confirm or reject.

## Ownership model

- A patient has an optional `doctor_id`.
- When a **doctor** creates a patient without choosing a doctor, that doctor
  becomes the owner automatically.
- Staff/admin can assign a doctor explicitly (`doctorId`).
- A doctor can only list/read patients, screenings, reports and static images
  where `Patient.doctor_id` equals their own user id. Other doctors get `403`.
- Staff and admins see the whole clinic.

If a patient has no assigned doctor, doctors will not see them until an
admin assigns one (admin/staff see everyone).

---

## 1. Seeded accounts

`python -m app.scripts.seed_data` creates these only if they do not exist:

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@drvisionai.local` | `ChangeMe-2026` |
| Staff | `operator@drvisionai.local` | `ChangeMe-2026` |

These are onboarding credentials. Change them immediately:

- Log in and use **Change password** in the account menu, or
- `POST /api/auth/change-password` with the current password.

The seeded password is documented here for setup; it is never displayed in the
app. It meets the minimum policy (≥ 8 chars, upper, lower, digit) but should not
be kept in a real clinic.

Password storage: **Argon2id** (`argon2-cffi`), per-password salt, never logged
or returned by the API.

---

## 2. Create a user (admin)

1. Sign in as admin.
2. Open **Admin → Users**.
3. Choose **Add user**, fill in name, email, role and an initial password.
4. Give the new user their email + initial password out of band. Ask them to
   change it at first login.

API equivalent:

```bash
curl -X POST http://127.0.0.1:5050/api/admin/users \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Dr. Meera Iyer",
    "email": "meera.iyer@clinic.example",
    "role": "doctor",
    "password": "Initial-Pass-2026"
  }'
```

Rules:

- Email must be unique and valid.
- Password: ≥ 8 characters, at least one uppercase, one lowercase and one digit.
- Role must be `admin`, `doctor` or `staff`.

### Create the first doctor

```bash
curl -X POST http://127.0.0.1:5050/api/admin/users \
  -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Dr. Rao","email":"rao@clinic.example","role":"doctor","password":"RaoClinic-2026"}'
```

The doctor immediately appears in the patient form's **Assigned doctor**
dropdown (`GET /api/patients/doctors`).

---

## 3. Change a role or deactivate someone

- **Admin → Users → role selector** changes the role (`PUT /api/admin/users/{id}`).
- **Deactivate** sets `is_active = false`. A deactivated user cannot log in, and
  their existing tokens stop working because the user is re-checked on every
  request.
- Deactivation is a soft disable: patient and screening history is preserved and
  the user is never deleted, so audits stay intact.

There is no self-service password reset by email yet. If a user is locked out,
an admin can set a temporary password:

- **UI**: not exposed yet; use the API below.
- **API**: `POST /api/admin/users/{id}/reset-password` with
  `{"newPassword": "Temporary-Pass-2026"}`.
- Share the temporary password out of band and ask the user to change it at
  next sign-in.

The reset endpoint enforces the same password policy and writes an audit entry
(`password_reset`).

---

## 4. Onboarding checklist for a clinic

1. Backend `.env` set (`APP_SECRET_KEY`, mail settings) and seeded.
2. Admin signs in and immediately changes the seeded password.
3. Admin creates one account per doctor and per screening assistant.
4. Admin assigns each existing patient an owning doctor if needed.
5. Doctor signs in, runs a test screening on a non-patient image, confirms the
   result, generates a PDF, and downloads it from **Reports**.
6. Staff signs in, registers a test patient, uploads an image, runs a screening,
   and checks that **Confirm diagnosis** is unavailable to them.
7. Configure Gmail SMTP (optional) — see `docs/EMAIL_SETUP.md`.
8. Back up `data/dr_vision_ai.db`, `data/uploads`, `data/gradcam`, `data/reports`.

---

## 5. What staff see in the explanation view

Staff can open **Explain** for a screening and present the result to a patient in
English, Hindi or Kannada. The copy is deliberately framed as *screening support*
(“the AI found signs consistent with…”, “a doctor will confirm”) rather than a
diagnosis, and the page shows the standard disclaimer.

Confirm/reject controls are rendered only for `admin` and `doctor`, and the API
rejects `POST /api/screenings/{id}/review` from a staff token.

---

## 6. Audit trail

Every meaningful action is recorded in `staff_actions` and visible under
**Admin → Activity** (`GET /api/admin/activity`):

- login, patient create/update, screening start, doctor review, referral,
  report generation, email attempt, user management.

Each entry stores the actor, role, action, target type/id, timestamp and a short
detail string. This is an operational audit log, not a certified medical record;
pair it with your clinic's own record-keeping policy (see `docs/LIMITATIONS.md`).
