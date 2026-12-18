# BedFlow AI – Intelligent Patient Bed Turnover Prediction System

**BedFlow AI** is a full-stack hospital operations and machine learning platform designed to predict patient discharge timing, bed sanitization durations, and upcoming bed readiness across departments, wards, and bed categories.

> **Clinical Safety & Demonstration Notice:** All patient records in development and seed workflows are synthetic (`SYN-*`). ML predictions represent operational planning estimates only — attending physicians retain sole authority over discharge approvals and clinical decisions.

---

## Architecture Overview

- **Frontend (`frontend/`)**: React 19 + TypeScript + Vite + Tailwind CSS v4 + Recharts + TanStack Query + React Hook Form + Zod.
- **Backend (`backend/`)**: FastAPI + Pydantic v2 + SQLAlchemy 2.x + Argon2id password hashing + JWT RBAC + ReportLab PDF/CSV reporting.
- **Database (`database/`)**: Normalized 22-table relational schema (PostgreSQL in production; portable SQLite fallback for local standalone development) + Alembic migrations + deterministic seed script.
- **Machine Learning (`ml/`)**: Synthetic hospital data generator, PII-stripping preprocessing pipeline, chronological 80/20 time-based validation comparing `Statistical Baseline`, `Random Forest`, `Gradient Boosting`, `HistGradientBoosting` (and `XGBoost` when available), empirical uncertainty intervals, and perturbation/feature importance explanations.

---

## Demo Accounts (Seeded)

| Role | Email | Password | Capabilities |
| :--- | :--- | :--- | :--- |
| **Hospital Administrator** | `admin@bedflow.ai` | `Admin@1234` | Full access: facility setup, users, analytics, ML retraining, audit logs |
| **Physician / Doctor** | `doctor@bedflow.ai` | `Doctor@1234` | Assigned patients, clinical progress, discharge readiness & approval |
| **Nursing Staff** | `nurse@bedflow.ai` | `Nurse@1234` | Ward beds, progress notes, initiate discharge (cannot approve) |
| **Housekeeping Staff** | `housekeeping@bedflow.ai` | `House@1234` | Bed sanitization queue, start/complete cleaning, report maintenance |
| **Reception / Admission** | `reception@bedflow.ai` | `Recep@1234` | Available beds, waiting list requests, authorized bed assignments |

---

## Quick Start (Local Development)

### 1. Backend & ML Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Apply Alembic migrations
alembic upgrade head

# Generate synthetic dataset & train initial ML models
python ..\ml\init_models.py

# Seed roles, hospital wards/beds, synthetic patients, and initial predictions
python ..\database\seed\seed_data.py

# Start FastAPI server on http://localhost:8000
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/api/docs`

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` and proxies `/api` to `http://localhost:8000`.


---

## Running Automated Tests

```powershell
# Backend + ML + E2E workflow tests
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend unit & component tests
cd frontend
npm test

# Frontend production build
npm run build
```

---

## Project Structure

```text
bedflow-ai/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # FastAPI REST endpoints (auth, dashboard, facility, patients, admissions, discharges, housekeeping, predictions, analytics, notifications)
│   │   ├── core/             # Config, DB engine, Argon2/JWT security, sliding-window rate limiting
│   │   ├── models/           # 22 normalized SQLAlchemy tables + partial unique active-assignment indexes
│   │   ├── schemas/          # Pydantic v2 request/response contracts
│   │   └── services/         # Transactional bed/discharge state machine, ML prediction & forecasting, CSV/PDF reports, audit logs
│   ├── tests/                # API, RBAC, business rules, E2E workflow, and ML pipeline tests
│   └── requirements.txt
├── ml/
│   ├── datasets/             # Synthetic hospital dataset generator & CSVs
│   ├── preprocessing/        # PII stripping, outlier clipping, scikit-learn ColumnTransformer, chronological split
│   ├── training/             # Multi-model training, time-based validation, statistical baseline fallback
│   ├── evaluation/           # MAE, RMSE, R², bias, residual quantiles, department metrics
│   ├── models/               # Joblib model artifacts & active_manifest.json
│   └── prediction/           # BedTurnoverPredictor inference + contributing factors
├── database/
│   ├── migrations/           # Alembic environment & schema revisions
│   └── seed/                 # Role permissions, 60 beds across 6 depts, synthetic patients & history
├── frontend/
│   ├── src/
│   │   ├── components/ui/    # Design system primitives, BedStatusCard, PredictionCard, Toast
│   │   ├── contexts/         # AuthContext
│   │   ├── layouts/          # Collapsible sidebar, mobile drawer, notifications bell
│   │   ├── pages/            # Dashboard, Beds, Patients, Predictions/Forecasting, Discharges, Housekeeping, Admissions, Analytics, Admin
│   │   ├── services/         # Fetch API client + file download helper
│   │   └── test/             # Vitest + React Testing Library tests
│   └── package.json
├── docs/
│   ├── API.md
│   └── DEPLOYMENT.md
├── render.yaml
└── .env.example
```

backend -- .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8
frontend -- npm run dev
