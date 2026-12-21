# ApplyPilot Architecture (Phase 1)

## Monorepo Layout

```text
ApplyPilot/
├── frontend/        # Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui
├── backend/         # FastAPI, SQLAlchemy 2.x, Alembic, Pydantic v2, psycopg3
├── ml/              # Modular ML matching & ranking package (Phase 1 scaffold)
├── automation/      # Modular job discovery & browser automation package (Phase 1 scaffold)
├── infrastructure/  # Dockerfiles & docker-compose (no local PostgreSQL)
└── docs/            # Architecture and Neon database setup guides
```

## Phase 1 Data & Auth Flow

1. **Client (`frontend/`)**:
   - Sends credentials or JWT Bearer tokens (`Authorization: Bearer <token>` and HttpOnly session cookie) to FastAPI over CORS-restricted origins.
2. **API (`backend/app/`)**:
   - Validates payloads with Pydantic v2.
   - Hashes passwords with `bcrypt` (12 salt rounds) and signs JWTs with `pyjwt`.
   - Reads/writes candidate accounts, profiles, and application preferences via SQLAlchemy 2.x sessions backed exclusively by **Neon Serverless PostgreSQL**.
3. **Database (Neon PostgreSQL)**:
   - Runtime application traffic connects through `DATABASE_URL` (Neon's `-pooler` PgBouncer endpoint) with `sslmode=require`, `pool_pre_ping=True`, `pool_recycle=300`, and `prepare_threshold=None`.
   - Schema migrations via Alembic use `DATABASE_URL_DIRECT` (Neon's direct non-pooled endpoint) with `NullPool`.
