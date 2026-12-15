# Known limitations

This document is intentionally blunt. DR Vision AI is a complete, working
demonstration of an explainable screening workflow. It is **not** a certified
medical device, and it should not be used for real clinical decisions in its
current state.

---

## 1. Clinical / model limitations

**The model is not clinically adequate.** On the 103 held-out IDRiD images:

| Metric | Value |
| --- | --- |
| Accuracy | 0.311 |
| Macro F1 | 0.237 |
| Macro ROC-AUC | 0.613 |

- Only **16** mild NPDR images exist in the training split and **5** in the test
  split, so that class is effectively unlearned (F1 = 0.000).
- The model is a lightweight CNN trained from scratch on CPU for 8 epochs. It is
  not pretrained, not ensembled, and not calibrated beyond softmax output.
- Predictions are sensitive to image quality, illumination, camera and
  laterality. There is no external or multi-site validation.
- No diabetic macular edema grading, no lesion segmentation, no vessel/optic
  disc analysis, no comparison with a human reader study.
- The “confidence” value is the softmax probability. It is **not** a calibrated
  probability of disease and must not be read as one.
- A high-confidence wrong answer is possible. The UI presents every result as
  requiring doctor confirmation.

**Do not** use this to triage, screen, or reassure real patients. A qualified
ophthalmologist must review every case. See `docs/MODEL.md` for provenance and
the retraining path.

## 2. Explainability limitations

- Grad-CAM is a coarse 2×2 feature grid upsampled for display. It highlights
  regions that influenced the score; it is **not** lesion detection and does not
  prove pathology.
- Bright areas can reflect normal anatomy, reflections, camera artifacts or
  dataset shortcuts (e.g. laterality, field of view).
- If Grad-CAM fails, the app says so and generates no placeholder heatmap.

## 3. Security limitations

- **Stateless JWTs**: logout only discards the token client-side. A stolen token
  remains valid until it expires (default 24 h). There is no server-side
  revocation list and no refresh-token rotation.
- **Login rate limiting is in-memory** (10 attempts / 5 min / IP). It resets on
  restart and does not coordinate across multiple processes. Put a real rate
  limiter (e.g. at the reverse proxy) in front of production.
- **No CSRF tokens** — acceptable only because auth is a bearer header rather
  than a cookie. Do not switch to cookie auth without adding CSRF protection.
- **No MFA / SSO.** No email-based password reset; an admin must set a temporary
  password.
- **SQLite** has no row-level security and limited concurrent-write behaviour.
  Fine for one clinic, not for multi-site or high concurrency. Move to
  PostgreSQL and encrypt at rest for production.
- **Patient data is not encrypted at rest.** Uploaded images, Grad-CAM maps,
  PDFs and the SQLite file sit on the local disk. Disk encryption and access
  controls are the operator's responsibility.
- **Audit log is application-level**, not tamper-evident. It is not a certified
  medical/legal record.
- Static patient assets are auth-protected (`/static/uploads`, `/static/gradcam`,
  `/static/reports`), and doctors are scoped to their own patients. Do not put
  those folders behind a public static server that bypasses Flask.
- PDFs contain identifiable patient data. Email delivery is not encrypted
  end-to-end; use it only per clinic policy.
- The application has no data-retention or deletion workflow. Backups and
  deletion are manual.
- No antivirus/content scanning beyond file type + decode validation.
- Dependency versions are pinned but not continuously patched; run
  `pip audit` / `npm audit` before deploying.

## 4. Localisation limitations

- English, Hindi and Kannada strings are best-effort. **They have not been
  reviewed by a clinician or professional translator.** Medical terminology in
  Hindi/Kannada in particular should be validated before patient use.
- Number, date and plural formatting is simple; there is no full ICU
  localisation.
- Only the patient-facing explanation copy and UI chrome are translated; PDF
  reports and admin wording are English.

## 5. Functional limitations

- Screening is synchronous: the HTTP request runs inference + Grad-CAM. On CPU
  the first request also loads the model, so it can take several seconds. There
  is no job queue or progress streaming.
- One image per screening; no stereo, montage or multi-field support.
- No DICOM input; JPEG/PNG only, ≤ 16 MB.
- No native mobile app. The web UI is responsive but not a medical workstation.
- Email supports STARTTLS on 587 only. Port 465 / implicit TLS is not wired in.
- Report PDFs are generated once and stored; editing a review afterwards does
  not rewrite an already-generated PDF (generate a new report instead).
- No pagination-virtualised tables beyond the API's `page`/`perPage`; very large
  clinics may want server-side filtering additions.
- No HL7/FHIR integration, no PACS, no billing/EMR integration.

## 6. Deployment limitations

- Development defaults (Flask dev server, Vite dev server, SQLite, seeded
  passwords) are not production hardening.
- `gunicorn` is Unix-only; on Windows use `waitress` (see `docs/SETUP.md`).
- No container image, IaC or CI pipeline is included.
- No automated backups, log rotation or monitoring.
- HTTPS, reverse proxy, firewall and OS patching are the operator's job.

## 7. What *is* genuine (so you know what not to doubt)

- Predictions come from a real trained checkpoint
  (`data/model/dr_vision_ai_model.pth`). There is no random or hardcoded output;
  a missing checkpoint produces an explicit `MODEL_UNAVAILABLE` error.
- Grad-CAM is computed from real gradients of the predicted class.
- PDFs are real ReportLab documents containing the uploaded image, the Grad-CAM
  overlay, probabilities and the latest doctor review.
- Email either reaches Gmail SMTP or fails honestly with `EMAIL_FAILED`. It never
  reports a false success.
- Role restrictions, doctor ownership scoping and protected static assets are
  enforced server-side and covered by the test suite and smoke test.
