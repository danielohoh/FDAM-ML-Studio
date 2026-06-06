"""Alembic environment configuration for FDAM ML Studio (Phase 4).

This env.py supports both:
- **Online async migrations** via ``run_async_migrations()`` using the async
  engine from ``src.db.session``. Used by ``alembic upgrade head`` etc.
- **Offline migrations** (SQL script generation) via ``run_migrations_offline()``.

The database URL is always read from ``src.config.settings.Settings.DATABASE_URL``
(environment variable or ``.env`` file), never from ``alembic.ini``. This keeps a
single source of truth and avoids hardcoded connection strings.

Autogenerate target metadata is ``src.db.base.Base.metadata``, which reflects all
ORM models imported below.
"""
from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

# ── Settings ──────────────────────────────────────────────────────────────────
from src.config.settings import get_settings

# ── Load all ORM models so metadata is fully populated ───────────────────────
# Import order matters: Base must see all Table definitions before autogenerate.
# Phase 4 models + Phase 6-B models must all be imported here so that
# Base.metadata contains every table for autogenerate and migration tracking.
from src.db.base import Base
from src.db.models import (  # noqa: F401 — registers all table metadata
    # Phase 6-B
    BrandORM,
    BrandRequiredItemORM,
    CompanyORM,
    # Phase 4
    DatasetORM,
    FeatureColumnMappingORM,
    FeatureTemplateItemORM,
    FeatureTemplateORM,
    ModelTypeORM,
    ModelVersionORM,
    PredictionLogORM,
    TrainingJobORM,
    WorkspaceORM,
)

_settings = get_settings()

# ── Alembic config ────────────────────────────────────────────────────────────
config = context.config

# Override sqlalchemy.url from Settings so we never depend on alembic.ini value.
config.set_main_option("sqlalchemy.url", _settings.DATABASE_URL)

# ── Logging setup ─────────────────────────────────────────────────────────────
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Target metadata (autogenerate source) ─────────────────────────────────────
target_metadata = Base.metadata


# ─────────────────────────────────────────────────────────────────────────────
# Offline mode — generates a SQL script without touching the DB
# ─────────────────────────────────────────────────────────────────────────────
def run_migrations_offline() -> None:
    """Generate a SQL migration script without a live DB connection.

    Useful for review/audit: ``alembic upgrade head --sql > migration.sql``
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# ─────────────────────────────────────────────────────────────────────────────
# Online async mode — runs migrations against a live DB
# ─────────────────────────────────────────────────────────────────────────────
def do_run_migrations(connection: Connection) -> None:
    """Execute migrations synchronously inside an async connection context."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and run migrations within it."""
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Entry point for online (live DB) migrations — called by Alembic CLI."""
    asyncio.run(run_async_migrations())


# ─────────────────────────────────────────────────────────────────────────────
# Dispatch
# ─────────────────────────────────────────────────────────────────────────────
if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
