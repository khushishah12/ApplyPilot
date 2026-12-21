"""Alembic environment configured for Neon PostgreSQL direct migrations."""

from logging.config import fileConfig
from urllib.parse import parse_qsl, urlsplit

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.models import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_migration_url() -> str:
    settings = get_settings()
    return settings.effective_direct_database_url


def _build_migration_connect_args(url: str) -> dict[str, object]:
    query_params = dict(parse_qsl(urlsplit(url).query))
    connect_args: dict[str, object] = {"connect_timeout": 15}
    if "sslmode" not in query_params:
        connect_args["sslmode"] = "require"
    return connect_args


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode using the direct Neon URL."""
    url = _get_migration_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using a direct Neon connection without pooling."""
    url = _get_migration_url()
    connectable = create_engine(
        url,
        poolclass=pool.NullPool,
        connect_args=_build_migration_connect_args(url),
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
