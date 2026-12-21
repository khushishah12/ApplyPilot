"""Unit tests for Neon PostgreSQL configuration, URL validation, and pooling settings."""

import pytest

from app.core.config import Settings, normalize_neon_postgres_url
from app.core.database import _build_connect_args


def test_normalize_rejects_sqlite() -> None:
    with pytest.raises(ValueError, match="cannot use SQLite"):
        normalize_neon_postgres_url("sqlite:///./local.db")


def test_normalize_rejects_empty_url() -> None:
    with pytest.raises(ValueError, match="cannot be empty"):
        normalize_neon_postgres_url("   ")


def test_normalize_converts_postgresql_to_psycopg_and_adds_ssl() -> None:
    raw = "postgresql://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb"
    normalized = normalize_neon_postgres_url(raw)
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=require" in normalized


def test_normalize_converts_postgres_scheme() -> None:
    raw = "postgres://user:pass@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=verify-full"
    normalized = normalize_neon_postgres_url(raw)
    assert normalized.startswith("postgresql+psycopg://")
    assert "sslmode=verify-full" in normalized


def test_normalize_rejects_ssl_disabled_on_neon() -> None:
    raw = "postgresql+psycopg://user:pass@ep-demo.us-east-2.aws.neon.tech/neondb?sslmode=disable"
    with pytest.raises(ValueError, match="cannot disable SSL"):
        normalize_neon_postgres_url(raw)


def test_pooler_connect_args_disable_prepared_statements() -> None:
    url = "postgresql+psycopg://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require"
    connect_args = _build_connect_args(url)
    assert connect_args["prepare_threshold"] is None
    assert connect_args["connect_timeout"] == 10


def test_settings_effective_direct_database_url() -> None:
    settings = Settings(
        DATABASE_URL="postgresql://u:p@ep-pooler.us-east-2.aws.neon.tech/neondb",
        DATABASE_URL_DIRECT="postgresql://u:p@ep-direct.us-east-2.aws.neon.tech/neondb",
        JWT_SECRET_KEY="a" * 32,
    )
    assert "-pooler" in settings.DATABASE_URL
    assert "ep-direct" in settings.effective_direct_database_url


def test_settings_cors_includes_frontend_url() -> None:
    settings = Settings(
        DATABASE_URL="postgresql://u:p@ep-pooler.us-east-2.aws.neon.tech/neondb",
        JWT_SECRET_KEY="b" * 32,
        FRONTEND_URL="https://app.applypilot.ai/",
        CORS_ORIGINS="http://localhost:3000",
    )
    assert settings.effective_cors_origins == [
        "http://localhost:3000",
        "https://app.applypilot.ai",
    ]
