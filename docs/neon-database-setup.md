# Neon PostgreSQL Setup Guide

ApplyPilot uses **Neon Serverless PostgreSQL** as its primary and only persistent relational database. There is **no** local PostgreSQL Docker service and **no** fallback to SQLite.

## 1. Driver & URL Format

ApplyPilot uses SQLAlchemy 2.x with the `psycopg` (psycopg3) driver (`psycopg[binary]`).

Required URL format:

```text
postgresql+psycopg://<USER>:<PASSWORD>@<HOST>/<DATABASE>?sslmode=require
```

> **Note:** If you copy a standard `postgresql://...` or `postgres://...` connection string from the Neon Console, ApplyPilot's config loader automatically normalizes the scheme to `postgresql+psycopg://` and ensures `sslmode=require` is set.

## 2. Pooled vs. Direct Connection Strings

Neon provides two endpoints in your project dashboard:

1. **Pooled connection (`DATABASE_URL`)** — hostname includes `-pooler` (PgBouncer in transaction pooling mode):
   - Used by FastAPI (`uvicorn`) for application requests.
   - Configured with `pool_pre_ping=True`, `pool_recycle=300`, and `prepare_threshold=None` to work cleanly with PgBouncer transaction pooling and Neon scale-to-zero.
2. **Direct connection (`DATABASE_URL_DIRECT`)** — direct compute hostname without `-pooler`:
   - Used by **Alembic** (`backend/alembic/env.py`) with `NullPool` for transactional DDL migrations and advisory locks.

## 3. Running Migrations Against Neon

From `backend/` (with `.env` populated at the repository root or `backend/.env`):

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

To verify the live database connection via the API:

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
```
