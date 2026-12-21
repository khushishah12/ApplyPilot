"""SQLAlchemy 2.x database engine, Neon pooler lifecycle, and session management."""

from collections.abc import Generator
import time
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings


def _build_connect_args(database_url: str) -> dict[str, Any]:
    """Build psycopg3 connection arguments tuned for Neon PostgreSQL."""
    parts = urlsplit(database_url)
    query_params = dict(parse_qsl(parts.query))
    connect_args: dict[str, Any] = {
        "connect_timeout": 10,
    }

    if "sslmode" not in query_params:
        connect_args["sslmode"] = "require"

    # Neon's -pooler endpoint uses PgBouncer in transaction mode.
    # Disabling automatic prepared statements in psycopg3 prevents statement collisions.
    hostname = (parts.hostname or "").lower()
    if "-pooler" in hostname or "neon.tech" in hostname:
        connect_args["prepare_threshold"] = None

    return connect_args


def create_neon_engine(settings: Settings) -> Engine:
    """Create a configured SQLAlchemy 2.x Engine for Neon PostgreSQL."""
    return create_engine(
        settings.DATABASE_URL,
        echo=settings.DB_ECHO,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        connect_args=_build_connect_args(settings.DATABASE_URL),
    )


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Lazily initialize and return the singleton SQLAlchemy engine."""
    global _engine
    if _engine is None:
        _engine = create_neon_engine(get_settings())
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the SQLAlchemy sessionmaker bound to the Neon engine."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(),
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
    return _session_factory


def dispose_engine() -> None:
    """Dispose all pooled connections cleanly on application shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
        _engine = None
    _session_factory = None


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that yields a transactional SQLAlchemy Session."""
    db = get_session_factory()()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_health() -> tuple[bool, float, str | None]:
    """Execute a lightweight query against Neon PostgreSQL to verify connectivity."""
    start = time.perf_counter()
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return True, latency_ms, None
    except SQLAlchemyError as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        # Never leak raw connection strings in error responses
        return False, latency_ms, type(exc).__name__
    except Exception as exc:
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return False, latency_ms, type(exc).__name__
