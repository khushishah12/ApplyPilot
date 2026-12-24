# ApplyPilot System Architecture

ApplyPilot is structured as modular services unified around **Neon Serverless PostgreSQL** as the single relational source of truth, **Cloudflare R2** for binary object storage, **Redis + Celery** for scheduled background work, and **FAISS / ML artifacts** for semantic retrieval and inference.

## High-Level Component Architecture

```mermaid
flowchart LR
    U["User Browser"] --> FE["Next.js App Router (Vercel)"]
    FE -->|REST + JWT| API["FastAPI Backend (backend/)"]

    API -->|SQLAlchemy 2.x + psycopg3 Pooled| NEON["Neon Serverless PostgreSQL"]
    ALEMBIC["Alembic Migrations (Direct Conn)"] -->|DDL| NEON

    API -->|PDF/DOCX & Screenshots| R2["Cloudflare R2 Private Storage"]
    API -->|Ground Answers| GEM["Gemini API (google-genai)"]
    API -->|Status Emails| GMAIL["Gmail API v1 (OAuth 2.0)"]
    API --> ML["ML & RAG Modules (ml/)"]
    ML -->|Per-User Indexes & Checkpoints| ART["Artifact / FAISS Storage"]

    BEAT["Celery Beat"] --> REDIS["Managed Redis"]
    REDIS --> WORK["Celery + Playwright Workers (automation/)"]
    WORK -->|Connectors & ATS Forms| EXT["Greenhouse / Lever / Public Feeds"]
    WORK -->|Results & Heartbeats| NEON
```

## Layer Responsibilities

### 1. Frontend (`frontend/`)
- Next.js App Router with TypeScript, Tailwind CSS, and Lucide icons (`output: "standalone"` in `next.config.ts`).
- Covers Authentication, Profile & Three-Resume Verification, Job Discovery (`Discovered` jobs + filtering/sorting/pagination), and the unified **Applications** workspace (`Application Tracker`, `Automation Queue`, `RAG Assistant`, and `Notifications & Monitoring`).

### 2. Backend API & Persistence (`backend/`)
- **Database (`backend/app/core/database.py`)**: Uses SQLAlchemy 2.x with `psycopg` (`postgresql+psycopg://`), `sslmode=require`, `pool_pre_ping=True`, `prepare_threshold=None` for PgBouncer `-pooler` endpoints, and explicit engine disposal on shutdown. Alembic migrations (`backend/alembic/versions/0001` through `0009_phase9_ops`) run exclusively via `alembic upgrade head` using `DATABASE_URL_DIRECT`; schema changes never run automatically on startup.
- **Data Isolation**: User-owned records (`resumes`, `applications`, `application_runs`, `application_screenshots`, `knowledge_documents`, `oauth_connections`, `notification_logs`) enforce `user_id` ownership checks at every endpoint and query.

### 3. Autonomous Discovery, NLP, ML, and RAG (`automation/` & `ml/`)
- **Discovery**: Scheduled Celery Beat tasks fetch public job feeds, Greenhouse/Lever boards, and official endpoints, normalizing URLs and canonical job identities to prevent duplicate records.
- **NLP**: Converts raw descriptions into structured `job_requirements`, `job_skills` (normalized via `skill_taxonomy`), `job_responsibilities`, and `job_qualifications` while leaving ambiguous constraints `UNKNOWN`.
- **Deep Learning & ML Recommendations**: Computes bi-encoder (`bi-encoder-finetuned-v1`) and cross-encoder scores plus calibrated suitability predictions (`job_suitability_predictions`, `resume_job_scores`, `resume_recommendations`) governed by hard rule-based eligibility (`eligibility_results`).
- **RAG Assistant**: Per-user Sentence Transformer + FAISS vector indices backed by `knowledge_documents` / `knowledge_chunks` feed grounded prompts to Gemini (`GEMINI_MODEL`) with stored `answer_sources` and `answer_approvals`.

### 4. Playwright Automation & 10-State Application Lifecycle
- **Modes**: `assisted` (fills fields, uploads resume, captures screenshot, waits in `AWAITING_APPROVAL`) and authorized `automatic` (submits only when user authorization is explicit and no safety/unknown-question stop triggers).
- **Canonical States**: `DISCOVERED`, `ANALYSED`, `RECOMMENDED`, `READY`, `AWAITING_APPROVAL`, `IN_PROGRESS`, `APPLIED`, `FAILED`, `SUBMISSION_UNKNOWN`, `ACTION_REQUIRED`.
- **Verification & Duplicate Prevention**: Only explicit post-submit confirmation yields `APPLIED`. Unclear submission outcomes transition to `SUBMISSION_UNKNOWN` and block automated retries under a `SELECT ... FOR UPDATE` user lock until the user resolves the status at `POST /api/v1/applications/{application_id}/resolve-unknown`.

### 5. Evidence, Notifications, and Monitoring
- **Screenshots**: Captured across form-fill, validation error, confirmation, and blocked states; uploaded to Cloudflare R2 (`users/{user_id}/screenshots/{run_id}/{stage}.png`) and accessed via short-lived (`expires_in=300`) presigned URLs.
- **Notifications**: `gmail_service.py` sends Gmail API notifications on `APPLIED`, `FAILED`, `ACTION_REQUIRED`, and `SUBMISSION_UNKNOWN`, logging outcomes to `notification_logs`.
- **Monitoring**: `security_logging.py` records worker heartbeats (`worker_heartbeats`), discovery source health, ML inference latency, API errors, and automation failures (`system_monitoring_events`) with automatic secret redaction.
