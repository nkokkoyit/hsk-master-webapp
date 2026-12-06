"""Alembic migration environment for HSK Master WebApp (SQLite + PostgreSQL 16)."""

from __future__ import annotations

import os
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from src.server.db_adapter import to_sqlalchemy_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = None


def _resolve_migration_url() -> str:
    """Resolve target DB URL from env vars (HSK_DATABASE_URL / HSK_DB_PATH) or alembic.ini."""
    if os.environ.get("HSK_DATABASE_URL", "").strip() or os.environ.get("HSK_DB_PATH", "").strip():
        return to_sqlalchemy_url()
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return to_sqlalchemy_url(configured)
    return to_sqlalchemy_url()


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (--sql generation without live DB connection)."""
    url = _resolve_migration_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against SQLite or PostgreSQL 16."""
    section = config.get_section(config.config_ini_section, {}) or {}
    section["sqlalchemy.url"] = _resolve_migration_url()

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
