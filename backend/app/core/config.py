"""Application configuration with strict Neon PostgreSQL and security validation."""

from functools import lru_cache
from typing import Annotated
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def normalize_neon_postgres_url(raw_url: str, *, field_name: str = "DATABASE_URL") -> str:
    """Validate and normalize a PostgreSQL URL for SQLAlchemy 2.x + psycopg3.

    - Rejects empty values and non-PostgreSQL backends (such as SQLite).
    - Normalizes ``postgres://`` and ``postgresql://`` to ``postgresql+psycopg://``.
    - Ensures ``sslmode=require`` is present unless another secure sslmode is set.
    """
    value = raw_url.strip()
    if not value:
        raise ValueError(f"{field_name} is required and cannot be empty.")

    lowered = value.lower()
    if lowered.startswith("sqlite"):
        raise ValueError(
            f"{field_name} cannot use SQLite. Neon PostgreSQL is required as the only relational database."
        )

    if lowered.startswith("postgres://"):
        value = "postgresql+psycopg://" + value[len("postgres://") :]
    elif lowered.startswith("postgresql://"):
        value = "postgresql+psycopg://" + value[len("postgresql://") :]
    elif lowered.startswith("postgresql+psycopg://"):
        pass
    elif lowered.startswith("postgresql+"):
        raise ValueError(
            f"{field_name} must use the psycopg driver (postgresql+psycopg://)."
        )
    else:
        raise ValueError(
            f"{field_name} must be a PostgreSQL connection URL (postgresql+psycopg://...)."
        )

    parts = urlsplit(value)
    if not parts.hostname:
        raise ValueError(f"{field_name} must include a valid database hostname.")

    query_params = dict(parse_qsl(parts.query, keep_blank_values=True))
    sslmode = query_params.get("sslmode", "").strip().lower()

    if "neon.tech" in parts.hostname.lower() and sslmode == "disable":
        raise ValueError(f"{field_name} cannot disable SSL for Neon PostgreSQL.")

    if not sslmode:
        query_params["sslmode"] = "require"

    rebuilt_query = urlencode(query_params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, rebuilt_query, parts.fragment))


class Settings(BaseSettings):
    """Environment-backed runtime settings for ApplyPilot API."""

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    ENVIRONMENT: str = Field(default="development")
    APP_NAME: str = Field(default="ApplyPilot API")
    API_V1_PREFIX: str = Field(default="/api/v1")

    # Neon PostgreSQL URLs (no fallback to SQLite or hardcoded credentials)
    DATABASE_URL: str
    DATABASE_URL_DIRECT: str | None = Field(default=None)

    # SQLAlchemy connection pool tuning
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=50)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_POOL_RECYCLE: int = Field(default=300, ge=30, le=3600)
    DB_ECHO: bool = Field(default=False)

    # Authentication & JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)
    COOKIE_NAME: str = Field(default="applypilot_access_token")
    COOKIE_SECURE: bool = Field(default=False)
    COOKIE_SAMESITE: str = Field(default="lax")

    # Cloudflare R2 Object Storage (Phase 2)
    R2_ACCOUNT_ID: str | None = Field(default=None)
    R2_ACCESS_KEY_ID: str | None = Field(default=None)
    R2_SECRET_ACCESS_KEY: str | None = Field(default=None)
    R2_BUCKET_NAME: str = Field(default="applypilot-resumes")
    R2_ENDPOINT_URL: str | None = Field(default=None)
    R2_PRESIGNED_URL_TTL_SECONDS: int = Field(default=300, ge=30, le=3600)
    MAX_RESUME_SIZE_BYTES: int = Field(default=10 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)

    # Redis, Celery & Job Discovery (Phase 3)
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/1")
    DISCOVERY_USER_AGENT: str = Field(
        default="ApplyPilotBot/0.3 (+https://applypilot.ai; polite-job-discovery)"
    )
    DISCOVERY_DEFAULT_SCAN_FREQUENCY_MINUTES: int = Field(default=1440, ge=15, le=10080)
    DISCOVERY_HTTP_TIMEOUT_SECONDS: int = Field(default=15, ge=3, le=60)

    # CORS & Frontend
    FRONTEND_URL: str = Field(default="http://localhost:3000")
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )

    # Gemini API & RAG Assistant (Phase 7)
    GEMINI_API_KEY: str | None = Field(default=None)
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash")
    RAG_MIN_SIMILARITY_THRESHOLD: float = Field(default=0.22, ge=0.0, le=1.0)

    # Gmail OAuth 2.0 Notifications & Token Security (Phase 9)
    GOOGLE_CLIENT_ID: str | None = Field(default=None)
    GOOGLE_CLIENT_SECRET: str | None = Field(default=None)
    GOOGLE_OAUTH_REDIRECT_URI: str = Field(
        default="http://localhost:8000/api/v1/notifications/gmail/callback"
    )
    OAUTH_TOKEN_ENCRYPTION_KEY: str | None = Field(default=None)

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        return normalize_neon_postgres_url(value, field_name="DATABASE_URL")

    @field_validator("DATABASE_URL_DIRECT")
    @classmethod
    def validate_database_url_direct(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return normalize_neon_postgres_url(value, field_name="DATABASE_URL_DIRECT")

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        secret = value.strip()
        if len(secret) < 32:
            raise ValueError("JWT_SECRET_KEY must be at least 32 characters long.")
        return secret

    @field_validator("COOKIE_SAMESITE")
    @classmethod
    def validate_samesite(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"lax", "strict", "none"}:
            raise ValueError("COOKIE_SAMESITE must be one of: lax, strict, none.")
        return normalized

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            origins = [item.strip().rstrip("/") for item in value.split(",") if item.strip()]
            return origins
        return [item.strip().rstrip("/") for item in value if item.strip()]

    @property
    def effective_cors_origins(self) -> list[str]:
        origins = list(dict.fromkeys(self.CORS_ORIGINS))
        frontend = self.FRONTEND_URL.strip().rstrip("/")
        if frontend and frontend not in origins:
            origins.append(frontend)
        return origins

    @property
    def effective_direct_database_url(self) -> str:
        """Return direct Neon URL for Alembic migrations, falling back to DATABASE_URL."""
        return self.DATABASE_URL_DIRECT or self.DATABASE_URL

    @property
    def effective_r2_endpoint_url(self) -> str | None:
        """Resolve Cloudflare R2 S3-compatible endpoint URL."""
        if self.R2_ENDPOINT_URL and self.R2_ENDPOINT_URL.strip():
            return self.R2_ENDPOINT_URL.strip().rstrip("/")
        if self.R2_ACCOUNT_ID and self.R2_ACCOUNT_ID.strip():
            return f"https://{self.R2_ACCOUNT_ID.strip()}.r2.cloudflarestorage.com"
        return None

    @property
    def r2_is_configured(self) -> bool:
        """Return True when required Cloudflare R2 credentials and bucket are present."""
        return bool(
            self.effective_r2_endpoint_url
            and self.R2_ACCESS_KEY_ID
            and self.R2_SECRET_ACCESS_KEY
            and self.R2_BUCKET_NAME
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
