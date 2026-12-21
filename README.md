# ApplyPilot

AI-powered autonomous job discovery and automated application platform.

## Phase 1 Foundation Scope
- **Monorepo structure**: `frontend/`, `backend/`, `ml/`, `automation/`, `infrastructure/`, `docs/`
- **Backend**: FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, psycopg3
- **Database**: Neon Serverless PostgreSQL (pooled runtime + direct Alembic migrations)
- **Authentication**: Registration, login, logout, bcrypt password hashing, JWT tokens, protected routes
- **Frontend**: Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, Lucide React
  - Landing page, Login, Register, Protected Dashboard Shell, Profile CRUD, Settings & Preferences CRUD, plus Phase 2–4 placeholders (Resumes, Job Discovery, Applications)

## Prerequisites
- Python 3.11+ (tested with Python 3.13)
- Node.js 20+ & npm
- A [Neon PostgreSQL](https://neon.tech) project (pooled + direct connection strings)

## Environment Setup

1. Copy `.env.example` to `.env` in the repository root:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Populate `.env` with your Neon connection strings (`DATABASE_URL` and `DATABASE_URL_DIRECT`) and a strong `JWT_SECRET_KEY`:
   ```powershell
   python -c "import secrets; print(secrets.token_urlsafe(64))"
   ```
   See [docs/neon-database-setup.md](docs/neon-database-setup.md) for URL format and SSL details.

## Running Locally

### 1. Backend (FastAPI + Alembic)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# Apply migrations to Neon PostgreSQL
.\.venv\Scripts\alembic.exe upgrade head

# Start FastAPI dev server
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

API documentation is available at `http://localhost:8000/docs` and health check at `http://localhost:8000/api/v1/health`.

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

### 3. Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

```powershell
cd frontend
npm run typecheck
npm run lint
npm run build
```

## Docker (Without Local PostgreSQL)

Ensure `.env` exists at the repository root with your Neon credentials, then run:

```powershell
docker compose -f infrastructure/docker-compose.yml up --build
```

To also start the optional Redis service reserved for future Celery phases:

```powershell
docker compose -f infrastructure/docker-compose.yml --profile workers up --build
```
