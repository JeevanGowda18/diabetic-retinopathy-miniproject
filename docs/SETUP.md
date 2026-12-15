# Setup and operations

This guide gets DR Vision AI running locally on Windows (PowerShell 5.1+) or
Linux/macOS. It also covers configuration, production notes and troubleshooting.

---

## 1. Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.11+ | Developed and tested with Python 3.13. `torch 2.14`, `torchvision 0.29`, `opencv-python 5.0` |
| Node.js 20+ | For Vite 8 / React 19 |
| Disk | ~4 GB for the IDRiD dataset + Python packages |
| CPU | Inference is CPU-only and works without a GPU |
| Network | Only needed for the first `pip install` / `npm install`, and for the optional IDRiD download |

Check:

```powershell
python --version
node --version
npm --version
```

---

## 2. Backend

```powershell
Set-Location backend

# Optional but recommended: a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1        # PowerShell
# source .venv/bin/activate          # Linux / macOS

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 2.1 Environment file

A working `backend/.env` is included with this copy (git-ignored). It contains a
random `APP_SECRET_KEY` and an empty `MAIL_PASSWORD`. If it is missing:

```powershell
Copy-Item .env.example .env
notepad .env
```

Minimum settings:

```dotenv
APP_SECRET_KEY=<at least 32 random characters>
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=helloeyediognatics@gmail.com
MAIL_PASSWORD=            # leave blank to keep email disabled
MAIL_DEFAULT_SENDER=helloeyediognatics@gmail.com
FRONTEND_URL=http://localhost:5173
```

Generate a strong key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit `.env`. `.gitignore` already excludes it.

### 2.2 Seed the first accounts

```powershell
python -m app.scripts.seed_data
```

This creates (only when missing):

| Role | Email | Password |
| --- | --- | --- |
| Admin | `admin@drvisionai.local` | `ChangeMe-2026` |
| Screening staff | `operator@drvisionai.local` | `ChangeMe-2026` |

Change these after the first login. See `docs/USER_MANAGEMENT.md`.

### 2.3 Run

```powershell
python run.py --port 5050
```

Startup prints the upload, Grad-CAM, report and model paths. Verify:

```powershell
Invoke-RestMethod http://127.0.0.1:5050/api/health
# {"app":"DR VISION AI","status":"ok"}
```

Useful flags:

```powershell
python run.py --port 5050 --debug     # Flask debug + TESTING
python run.py --host 0.0.0.0          # expose on the LAN (development only)
```

### 2.4 Model

The trained checkpoint is expected at:

```
data/model/dr_vision_ai_model.pth
```

If it is missing, the app fails honestly with a clear
`MODEL_UNAVAILABLE` response instead of inventing a prediction. Train it:

```powershell
# The dataset is already under data/datasets/idrid in this copy.
python -m app.scripts.train_model --dataset-root ..\data\datasets\idrid --epochs 8 --batch-size 16
```

If the dataset folder is empty, omit `--dataset-root` and the script downloads
the IDRiD grading archive from Zenodo. Training writes:

- `data/model/dr_vision_ai_model.pth`
- `data/model/metrics.json`
- console/log output (see `data/model/train.log`)

See `docs/MODEL.md` for provenance, architecture and metrics.

---

## 3. Frontend

```powershell
Set-Location frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies:

- `/api/*` → `http://127.0.0.1:5050`
- `/static/*` → `http://127.0.0.1:5050`

To point at another backend:

```powershell
$env:VITE_API_TARGET = "http://192.168.1.20:5050"
npm run dev
```

### 3.1 Production build

```powershell
npm run build      # tsc --noEmit && vite build
npm run preview    # serve dist/ locally
```

`dist/` is static; serve it with Nginx, Caddy, IIS or any static host and proxy
`/api` and `/static` to the Flask process.

---

## 4. Production notes

- Set `FLASK_ENV=production` (the app refuses to start with the default dev
  secret in production).
- Use a strong `APP_SECRET_KEY`, HTTPS, and a reverse proxy.
- `gunicorn` is Unix-only. On Windows use `waitress`:
  ```powershell
  python -m pip install waitress
  waitress-serve --listen=0.0.0.0:5050 app:create_app
  ```
  On Linux/macOS: `python run.py --gunicorn`.
- SQLite is fine for a single clinic; use PostgreSQL for multi-site use.
- Back up `data/dr_vision_ai.db`, `data/uploads`, `data/gradcam`, `data/reports`
  and `data/model`.
- Patient assets are protected by bearer auth. Do not put them behind a public
  static server that bypasses Flask.

---

## 5. Tests

```powershell
Set-Location backend
python -m pytest -q
```

The suite uses a throwaway temp database and temp upload/report folders, so it
never touches development data. It covers auth, patient CRUD, upload
validation, real inference, doctor review, PDF generation, honest email failure
and the dashboard.

Live HTTP smoke test (backend must be running):

```powershell
python scripts\smoke_test.py --base-url http://127.0.0.1:5050
```

It exercises login → patient → upload → real inference + Grad-CAM → review →
PDF → email failure → staff RBAC → doctor isolation.

---

## 6. Troubleshooting

| Symptom | Fix |
| --- | --- |
| `ModuleNotFoundError: app` | Run commands from `backend/`, not the repository root |
| `Model checkpoint not found` | Train the model, or check `MODEL_PATH` in `.env` |
| `Email is not configured` | Expected until `MAIL_PASSWORD` is set — see `docs/EMAIL_SETUP.md` |
| Port 5050 in use | `python run.py --port 5051`, then set `VITE_API_TARGET` |
| CORS / network error in browser | Use the Vite dev server (it proxies) or add the frontend origin to `FRONTEND_URL` |
| Login says invalid credentials | Run `python -m app.scripts.seed_data`; the seeded password is `ChangeMe-2026` |
| Blank patient image | The asset requires the bearer token; the UI fetches it as an authenticated blob. Check the browser console and that you are logged in |
| `Too many login attempts` | In-memory rate limit (10 per 5 min per IP); wait or restart the backend in development |
| Slow first screening | The model is loaded lazily on first inference (CPU) |
