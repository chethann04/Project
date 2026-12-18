# BedFlow AI Deployment Guide

## 1. Database (Managed PostgreSQL / Supabase)
1. Provision a PostgreSQL 16 database.
2. Copy `.env.example` to `.env` and set `DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db>?sslmode=require`.
3. Run Alembic migrations:
   ```bash
   cd backend
   alembic upgrade head
   ```
4. Initialize ML models and seed initial roles/facility/demo data:
   ```bash
   python ../ml/init_models.py
   python ../database/seed/seed_data.py
   ```

## 2. Backend (Render / Container)
- A `render.yaml` blueprint is included for direct Python deployment.
- Required environment variables:
  - `DATABASE_URL`
  - `SECRET_KEY` (64+ char cryptographically random secret)
  - `CORS_ORIGINS` (e.g., `https://your-vercel-app.vercel.app`)
  - `ENVIRONMENT=production`
  - `DEBUG=false`

## 3. Frontend (Vercel)
- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- `frontend/vercel.json` is configured for React Router SPA rewrites.
- Set `VITE_API_BASE_URL=https://your-backend-host/api`.

## 4. Security Checklist Before Clinical Production Use
- Rotate `SECRET_KEY` and disable or remove seeded demo passwords.
- Enforce HTTPS/TLS termination at ingress and restrict `CORS_ORIGINS` to known frontend origins.
- Configure automated PostgreSQL backups and retention policies.
- Complete institutional HIPAA / local healthcare data governance review before ingesting non-synthetic patient records.
