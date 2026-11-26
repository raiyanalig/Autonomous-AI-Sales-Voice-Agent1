"""Alembic migration environment configured for SalesPilot AI models."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Import all models via app.models so Base.metadata includes every table.
import app.models  # noqa: F401
from app.core.config import settings
from app.database.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_database_url() -> str:
    """Resolve DB URL from `-x db_url=...`, Alembic config, or Pydantic Settings."""
    x_args = context.get_x_argument(as_dictionary=True)
    configured_url = config.get_main_option("sqlalchemy.url") or None
    db_url = x_args.get("db_url") or configured_url or settings.DATABASE_URL
    if not db_url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL in .env or environment "
            "variables before running Alembic migrations."
        )
    return db_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode without opening a live DB connection."""
    url = get_database_url()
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
    """Run migrations in 'online' mode using a pooled SQLAlchemy connection."""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_database_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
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
