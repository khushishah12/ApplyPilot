# ApplyPilot Production Deployment Guide

ApplyPilot separates stateful persistence, object storage, and queuing from stateless container/edge compute so every service scales cleanly without local PostgreSQL or local disk dependencies.

## Target Production Topology

| Component | Recommended Host | Artifact / Config |
|---|---|---|
| **Frontend** | Vercel | `frontend/`, `frontend/vercel.json`, `frontend/next.config.ts` |
| **FastAPI Backend** | Container host (Docker / Cloud Run / Render / Fly.io) | `infrastructure/Dockerfile.backend` |
| **Celery + Playwright Workers & Beat** | Container host with Chromium runtime | `infrastructure/Dockerfile.worker` |
| **Relational Database** | Neon Serverless PostgreSQL | `DATABASE_URL` (pooled) + `DATABASE_URL_DIRECT` (migrations) |
| **Queue / Broker** | Managed Redis (Upstash / Redis Cloud) | `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` |
| **Binary Storage** | Cloudflare R2 | `R2_*` credentials + private bucket `applypilot-resumes` |
| **ML Artifacts & Tracking** | Artifact storage + MLflow | `ml/artifacts/`, `ml/experiments/` |

---

## 1. Neon PostgreSQL Preparation

1. Create a production Neon project and obtain **two** connection strings:
   - **Pooled (`-pooler`)** -> `DATABASE_URL=postgresql+psycopg://<user>:<pass>@<host>-pooler.<region>.aws.neon.tech/<db>?sslmode=require`
   - **Direct (non-pooler)** -> `DATABASE_URL_DIRECT=postgresql+psycopg://<user>:<pass>@<host>.<region>.aws.neon.tech/<db>?sslmode=require`
2. Run Alembic migrations from CI/CD or a release job (never on web app startup):

```bash
cd backend
alembic upgrade head
```

---

## 2. Backend & Worker Container Deployment

Build and run via `infrastructure/docker-compose.yml` or push images to your container registry:

- **Backend image** (`infrastructure/Dockerfile.backend`): installs Python dependencies from `backend/requirements.txt`, copies `backend/` and `ml/`, and runs `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
- **Worker image** (`infrastructure/Dockerfile.worker`): installs Chromium OS dependencies and `playwright install chromium`, copies `backend/`, `ml/`, and `automation/`.
  - **Worker command**: `celery -A applypilot_automation.workers.celery_app worker -l info`
  - **Scheduler (Beat) command**: `celery -A applypilot_automation.workers.celery_app beat -l info`

### Required Production Environment Variables

Configure all secrets in your hosting provider's secret manager (never deploy `.env` with dev secrets):

- **Database**: `DATABASE_URL`, `DATABASE_URL_DIRECT`
- **Auth & Security**: `ENVIRONMENT=production`, `JWT_SECRET_KEY` (unique 64+ char secret), `COOKIE_SECURE=true`, `CORS_ORIGINS=https://your-domain.vercel.app`, `FRONTEND_URL=https://your-domain.vercel.app`
- **Cloudflare R2**: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_ENDPOINT_URL`, `R2_PRESIGNED_URL_TTL_SECONDS=300`
- **AI & Notifications**: `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.5-flash`, `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI=https://api.your-domain.com/api/v1/notifications/gmail/callback`, `OAUTH_TOKEN_ENCRYPTION_KEY`
- **Queue**: `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`

---

## 3. Frontend Deployment (Vercel)

1. Import the repository into Vercel with Root Directory set to `frontend/`.
2. `frontend/vercel.json` specifies `installCommand: "npm ci"`, `buildCommand: "npm run build"`, and `framework: "nextjs"`.
3. Set `NEXT_PUBLIC_API_URL=https://api.your-domain.com/api/v1` and `NEXT_PUBLIC_APP_NAME=ApplyPilot` in Vercel Environment Variables.

---

## 4. Post-Deployment Verification Checklist

1. `GET https://api.your-domain.com/api/v1/health` returns HTTP 200 with Neon latency check.
2. `GET /api/v1/monitoring/overview` (authenticated) shows healthy worker heartbeats and discovery source states without secrets in logs.
3. Verify Gmail OAuth redirect URI matches `GOOGLE_OAUTH_REDIRECT_URI` in Google Cloud Console before connecting a user account.
