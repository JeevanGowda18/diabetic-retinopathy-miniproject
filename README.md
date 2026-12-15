# DR Vision AI

**Explainable AI for diabetic retinopathy (DR) screening.**

DR Vision AI is a full-stack screening-support platform for primary and rural eye
care. A user uploads a retinal fundus photograph, a genuinely trained five-class
PyTorch CNN returns a DR stage with calibrated class probabilities, and a real
Grad-CAM heatmap shows where the model looked. Doctors can review and confirm
results; screening staff can register patients, run screenings, explain results
in English / Hindi / Kannada, and record referrals — but cannot diagnose.

> **Medical notice:** this is screening *support*, not a diagnosis. Every AI
> result must be confirmed by a qualified ophthalmologist before any clinical
> decision.

---

## What is included

| Layer | Technology |
| --- | --- |
| Frontend | React 19 + TypeScript + Vite, Tailwind CSS 4, Framer Motion, GSAP, Lucide, Recharts, React Router, React Query, Axios, React Dropzone |
| Backend | Flask 3, SQLAlchemy 2, SQLite, PyJWT, Argon2id, PyTorch, OpenCV, NumPy, Pillow, ReportLab |
| AI | Custom five-class CNN (`dr-lightweight-cnn-v1`), 384×384 input, CPU inference, genuine Grad-CAM |
| Reports | Branded multi-page PDF (patient, images, Grad-CAM, probabilities, review, disclaimer) |
| Email | Gmail SMTP with PDF attachment, honest failure when SMTP is not configured |
| Languages | English, हिन्दी, ಕನ್ನಡ for patient-facing explanations |
| Security | Hashed passwords, JWT bearer auth, role-based access, validated uploads, protected patient assets |

### Screens and workflows

- Public landing page with animated eye-scan story
- Login, role-aware dashboard, patient registry
- Guided upload + real AI screening with an eye-scan animation
- Results page: original vs Grad-CAM, probability bars, confidence ring
- Doctor review / confirmation and referral tracking
- Multilingual patient explanation view
- PDF reports: preview, download, email
- Admin console: users, activity audit, model info, email/health configuration
- Staff workspace and help centre

---

## Quick start (Windows PowerShell)

Two terminals are needed.

### 1. Backend

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Configure secrets (already created for this copy; edit mail password there)
Copy-Item .env.example .env   # only if .env is missing
notepad .env

# First run only: create the initial admin + staff accounts
python -m app.scripts.seed_data

python run.py --port 5050
```

The API is ready when <http://127.0.0.1:5050/api/health> returns
`{"app": "DR VISION AI", "status": "ok"}`.

### 2. Frontend

```powershell
Set-Location frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` and `/static` to the backend
on port 5050.

### 3. Sign in

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@drvisionai.local` | `ChangeMe-2026` |
| Screening staff | `operator@drvisionai.local` | `ChangeMe-2026` |

Change these immediately after first login (see `docs/USER_MANAGEMENT.md`).
The seeded password is intentionally documented for onboarding; it is never
shown in the UI.

> The bundled `backend/.env` already contains a random `APP_SECRET_KEY` and an
> **empty** `MAIL_PASSWORD`. Email therefore fails honestly until you add a
> Gmail App Password — see `docs/EMAIL_SETUP.md`.

---

## Model

- Dataset: **IDRiD — Disease Grading** (Zenodo record `17219542`), official
  training/testing split: 413 train-pool images, 103 held-out test images.
- Architecture: `DRVisionAICNN`, ~2.5 M parameters, five classes
  (`No DR`, `Mild NPDR`, `Moderate NPDR`, `Severe NPDR`, `Proliferative DR`).
- Preprocessing shared by training and inference: aspect-preserving resize +
  pad, CLAHE, mild denoise, ImageNet normalization.
- Honest held-out metrics (current checkpoint): accuracy **0.311**, macro-F1
  **0.237**, macro ROC-AUC **0.613** on 103 unseen images. This is a small
  research-grade model, not a clinically validated device. See
  `docs/MODEL.md` and `docs/LIMITATIONS.md`.

Retrain (dataset is already under `data/datasets/idrid`):

```powershell
Set-Location backend
python -m app.scripts.train_model --dataset-root ..\data\datasets\idrid --epochs 8 --batch-size 16
```

If the dataset is absent, the script downloads it from Zenodo first.

---

## Tests

```powershell
Set-Location backend
python -m pytest -q                 # 12 tests, isolated temp DB
```

With the backend running, exercise the real HTTP workflow end to end:

```powershell
Set-Location backend
python scripts\smoke_test.py --base-url http://127.0.0.1:5050
```

The smoke test performs login → patient → upload → real inference + Grad-CAM →
doctor review → PDF → honest email failure → staff RBAC → doctor isolation.

Frontend type-check and production build:

```powershell
Set-Location frontend
npm run build
```

---

## Project layout

```
backend/
  app/
    ai/                 model, preprocessing, inference, Grad-CAM
    api/                auth, patients, screenings, reports, admin, health
    services/           prediction, report, email, audit
    scripts/            train_model, seed_data, smoke_test
    static_views.py     authenticated uploads / Grad-CAM / reports
  tests/                isolated API tests
  run.py                development entry point
  .env.example          configuration template
frontend/
  src/
    api/                Axios client + typed endpoint helpers
    auth/               JWT auth provider
    components/         UI, layout, results, screening components
    hooks/              React Query hooks
    i18n/               EN / HI / KN translations
    pages/              all screens
data/
  datasets/idrid/       IDRiD grading images + labels
  model/                trained checkpoint, metrics.json, train.log
  uploads/ gradcam/ reports/   runtime patient data (git-ignored)
docs/
  SETUP.md API.md MODEL.md EMAIL_SETUP.md USER_MANAGEMENT.md LIMITATIONS.md
```

---

## Documentation

- [Setup and operations](docs/SETUP.md)
- [API reference](docs/API.md)
- [Model and dataset provenance](docs/MODEL.md)
- [Email / Gmail SMTP setup](docs/EMAIL_SETUP.md)
- [Users, roles and onboarding](docs/USER_MANAGEMENT.md)
- [Known limitations](docs/LIMITATIONS.md)

## Security notes

- Passwords are hashed with Argon2id; JWTs are signed and expire after 24 h.
- Patient images, Grad-CAM maps and PDFs are **not public**: every
  `/static/uploads`, `/static/gradcam`, `/static/reports` request requires a
  bearer token, and doctors can only load assets for their own patients.
- Uploads are extension- and content-validated (JPEG/PNG, ≤16 MB, decodable).
- Secrets live in `backend/.env` (git-ignored). Never commit `.env`.
- See `docs/LIMITATIONS.md` for the honest security and clinical caveats.
