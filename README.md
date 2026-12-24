# ApplyPilot

**ApplyPilot** is an AI-powered autonomous job discovery, matching, RAG application answering, Playwright automation, and verified application tracking platform backed by **Neon Serverless PostgreSQL**.

---

## Core Capabilities (Phases 1–9)

1. **Foundation & Neon Persistence (`backend/`, `frontend/`)**: Next.js App Router + TypeScript + Tailwind CSS UI and FastAPI + SQLAlchemy 2.x + psycopg3 + Alembic backend connected strictly to Neon PostgreSQL (pooled runtime, direct migrations, SSL enforced).
2. **User Profile & Three-Resume Intelligence**: Enforced 3 active PDF/DOCX resumes per user with Cloudflare R2 object storage, PyMuPDF/python-docx + spaCy extraction, and user verification workflows.
3. **Autonomous Job Discovery (`automation/`)**: Modular discovery connectors (Greenhouse, Lever, public feeds, official endpoints), personalized query generation, Redis/Celery + Celery Beat scheduled scans, deduplication, and job lifecycle tracking.
4. **NLP Job Processing**: Cleans job descriptions, normalizes technical skills via configurable taxonomy, separates hard vs. preferred qualifications, and keeps unstated constraints `UNKNOWN`.
5. **Deep Learning Resume-to-Job Matching (`ml/`)**: Candidate-split training/evaluation (`480` pairs across `16` candidates), TF-IDF baseline, `all-MiniLM-L6-v2` / `all-mpnet-base-v2`, contrastive fine-tuned bi-encoder (`bi-encoder-finetuned-v1`), cross-encoder reranking, and FastAPI inference endpoints.
6. **Calibrated ML Recommendations & Hard Eligibility**: Compares Logistic Regression, Random Forest, XGBoost, and calibrated PyTorch MLP suitability predictions alongside rule-based eligibility (`ELIGIBLE`, `INELIGIBLE`, `UNKNOWN`) that overrides ML scores.
7. **RAG Application Assistant**: Per-user isolated Sentence Transformer + FAISS vector retrieval over verified profile and resume knowledge, grounded answer generation via Gemini (`google-genai`), source citations, and explicit approval tracking.
8. **Playwright Job Application Engine**: Assisted and authorized automatic Playwright application adapters (Greenhouse, Lever, generic HTML forms) with safety stops on CAPTCHA/OTP/login gates or sensitive/unknown questions, pre-submit screenshots, and human review/submit gates.
9. **Verification, Tracking, Notifications & Monitoring**:
   - **10-State Application Lifecycle**: `DISCOVERED`, `ANALYSED`, `RECOMMENDED`, `READY`, `AWAITING_APPROVAL`, `IN_PROGRESS`, `APPLIED`, `FAILED`, `SUBMISSION_UNKNOWN`, `ACTION_REQUIRED`.
   - **Ambiguity Guard & Duplicate Prevention**: Ambiguous submissions become `SUBMISSION_UNKNOWN` and block blind retries under PostgreSQL row locks until resolved manually.
   - **Private Evidence & Gmail OAuth 2.0**: Screenshots stored in Cloudflare R2 with short-lived presigned URLs (`expires_in=300`); Gmail API OAuth 2.0 status emails with Fernet-encrypted tokens stored in Neon.
   - **Monitoring**: Worker heartbeats, discovery source health, ML inference latency logs, API error logging, and secret-redacted telemetry.

---

## Project Structure

- `frontend/` — Next.js App Router web application (`vercel.json`, `next.config.ts` with `output: "standalone"`)
- `backend/` — FastAPI REST API, SQLAlchemy 2.x models, Alembic migrations (`0001`–`0009`), services, and pytest suite
- `ml/` — Deep Learning & ML training, evaluation, RAG FAISS retrieval, and NLP pipelines
- `automation/` — Playwright application engine, job discovery connectors, and Celery workers/Beat schedule
- `infrastructure/` — Dockerfiles (`Dockerfile.backend`, `Dockerfile.frontend`, `Dockerfile.worker`) and `docker-compose.yml`
- `docs/` — Architecture, ML training/evaluation, security, and deployment documentation

---

## Quick Start (Windows Launchers & CLI)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` in the repository root and set real credentials:
- `DATABASE_URL` (Neon pooled `-pooler` string with `postgresql+psycopg://...?sslmode=require`)
- `DATABASE_URL_DIRECT` (Neon direct string for Alembic migrations)
- `JWT_SECRET_KEY` (64+ char secret)
- Optional integrations: `R2_*` (Cloudflare R2), `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` / `OAUTH_TOKEN_ENCRYPTION_KEY`, and `REDIS_URL` / `CELERY_*`

### 2. Apply Neon Database Migrations

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

### 3. Start Services

Windows convenience scripts in the repository root:
- `start-backend.bat` — launches FastAPI Uvicorn server on `http://localhost:8000` (Swagger API docs at `/docs`)
- `start-frontend.bat` — launches Next.js dev server on `http://localhost:3000`
- `start-all.bat` — opens backend and frontend together

Or start manually:

```powershell
# Backend
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000

# Frontend
cd frontend
npm run dev

# Celery Worker & Beat (with Redis running)
cd automation
celery -A applypilot_automation.workers.celery_app worker -l info
celery -A applypilot_automation.workers.celery_app beat -l info
```

---

## API Documentation & Key Phase 9 Endpoints

Interactive OpenAPI documentation is served at `http://localhost:8000/docs`. Key operational endpoints under `/api/v1`:

- `GET /api/v1/health` — Neon connectivity & latency probe
- `GET /api/v1/applications/tracker` — Search, filter (all 10 lifecycle states), sort, and paginate tracked applications
- `POST /api/v1/applications/prepare` — Prepare Assisted or Authorized Automatic Playwright application run
- `POST /api/v1/applications/{application_id}/resolve-unknown` — Resolve `SUBMISSION_UNKNOWN` after verifying screenshot/inbox
- `GET /api/v1/applications/runs/{run_id}/screenshots/{screenshot_id}/presigned-url` — Short-lived Cloudflare R2 screenshot access link
- `GET /api/v1/notifications` & `/api/v1/notifications/gmail/*` — Notification logs and Gmail OAuth 2.0 flow
- `GET /api/v1/monitoring/overview` — Worker heartbeats, discovery source health, ML telemetry, and error logs

---

## Automated Verification

```powershell
# Backend full unit & E2E integration suite (isolated store + mock ATS server)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Live Neon persistence check (requires valid Neon URLs in .env)
$env:RUN_LIVE_NEON_TESTS="1"
.\.venv\Scripts\python.exe -m pytest tests\test_neon_live_persistence.py -v

# Frontend checks
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Documentation Index

- [Architecture Documentation](docs/architecture.md)
- [ML Training & Evaluation](docs/ml-training-and-evaluation.md)
- [Security Documentation](docs/security.md)
- [Deployment Instructions](docs/deployment.md)
