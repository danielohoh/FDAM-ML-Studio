"""PostgreSQL-backed ModelVersionRepository implementation (Phase 4-D).

Uses a **synchronous** SQLAlchemy engine so the interface matches the existing
Phase 1-3 call chain (no ``await`` required from callers).

Key design decisions:
- ``(model_name, version)`` composite natural key — matches the existing JSON backend.
- ``promote_to_production`` uses a single transaction to atomically demote any
  existing production version to ``staging`` and promote the target to
  ``production``.  This prevents double-promotion under concurrent writes.
- ``metrics`` and ``feature_schema`` are stored as JSON columns to accommodate
  task-specific variable-structure data.

Note on datetime handling:
    ``ModelRecord.created_at`` is an ISO 8601 string in the dataclass, but the
    ORM stores it as a ``datetime`` object.  This repository converts between
    the two on every read.

Verification::

    >>> from src.repositories.postgres.model_version_pg_repo import ModelVersionPgRepository
    >>> from src.repositories.model_version_repo import ModelVersionRepository
    >>> import os; os.environ["SYNC_DATABASE_URL"] = "sqlite://"
    >>> isinstance(ModelVersionPgRepository(), ModelVersionRepository)
    True
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import Session, sessionmaker

from src.config.constants import STATUS_ARCHIVED, STATUS_PRODUCTION, STATUS_STAGING
from src.db.base import Base
from src.db.models.model_version import ModelVersionORM
from src.registry.model_registry import ModelRecord

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))


def _orm_to_record(row: ModelVersionORM) -> ModelRecord:
    """Convert a :class:`ModelVersionORM` row to a :class:`ModelRecord` dataclass."""
    created_at = row.created_at
    if created_at is not None:
        if created_at.tzinfo is None:
            # SQLite returns naive datetime; treat as KST for display
            created_at = created_at.replace(tzinfo=_KST)
        created_at_str = created_at.astimezone(_KST).isoformat(timespec="seconds")
    else:
        created_at_str = datetime.now(_KST).isoformat(timespec="seconds")

    return ModelRecord(
        model_name=row.model_name,
        version=row.version,
        task=row.task,
        algorithm=row.algorithm,
        status=row.status,
        model_dir=row.model_dir,
        primary_metric=row.primary_metric,
        primary_value=float(row.primary_value),
        created_at=created_at_str,
        metrics=dict(row.metrics) if row.metrics else {},
        feature_schema=dict(row.feature_schema) if row.feature_schema else {},
    )


class ModelVersionPgRepository:
    """PostgreSQL-backed ModelVersionRepository.

    Creates a synchronous SQLAlchemy engine on instantiation from
    ``Settings.SYNC_DATABASE_URL`` (or the provided ``sync_url``).
    Tables are created automatically if they do not yet exist (useful for
    SQLite in tests; Alembic handles PostgreSQL schema management).

    Args:
        sync_url: Override the database URL.  When ``None``, reads from
                  ``Settings.SYNC_DATABASE_URL``.
    """

    def __init__(self, sync_url: str | None = None) -> None:
        from src.config.settings import get_settings

        url = sync_url or get_settings().SYNC_DATABASE_URL
        connect_args = {"check_same_thread": False} if "sqlite" in url else {}
        self._engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        self._SessionLocal = sessionmaker(
            bind=self._engine, autoflush=False, autocommit=False
        )

        # Auto-create tables for SQLite (dev/test). PostgreSQL uses Alembic.
        if "sqlite" in url:
            Base.metadata.create_all(self._engine)

    @contextmanager
    def _session(self) -> Iterator[Session]:
        session = self._SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ── ModelVersionRepository interface ─────────────────────────────────

    def save(self, record: ModelRecord) -> ModelRecord:
        """Insert a new model version row from a :class:`ModelRecord`.

        Args:
            record: A fully constructed :class:`ModelRecord` with all fields set.

        Returns:
            The persisted :class:`ModelRecord`.
        """
        with self._session() as session:
            row = ModelVersionORM(
                model_name=record.model_name,
                version=record.version,
                task=record.task,
                algorithm=record.algorithm,
                status=record.status,
                model_dir=record.model_dir,
                primary_metric=record.primary_metric,
                primary_value=record.primary_value,
                metrics=dict(record.metrics) if record.metrics else {},
                feature_schema=dict(record.feature_schema) if record.feature_schema else {},
            )
            session.add(row)
            session.flush()
            return _orm_to_record(row)

    def get_by_name_version(
        self, model_name: str, version: str
    ) -> ModelRecord | None:
        """Return the :class:`ModelRecord` for ``(model_name, version)``, or ``None``."""
        with self._session() as session:
            row = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == model_name,
                    ModelVersionORM.version == version,
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return _orm_to_record(row)

    def list_all(self) -> list[ModelRecord]:
        """Return all model versions ordered by ``(model_name, version)`` ascending."""
        with self._session() as session:
            rows = session.execute(
                select(ModelVersionORM).order_by(
                    ModelVersionORM.model_name.asc(),
                    ModelVersionORM.version.asc(),
                )
            ).scalars().all()
            return [_orm_to_record(r) for r in rows]

    def list_by_name(self, model_name: str) -> list[ModelRecord]:
        """Return all versions of ``model_name`` ordered by ``version`` ascending."""
        with self._session() as session:
            rows = session.execute(
                select(ModelVersionORM)
                .where(ModelVersionORM.model_name == model_name)
                .order_by(ModelVersionORM.version.asc())
            ).scalars().all()
            return [_orm_to_record(r) for r in rows]

    def promote_to_production(
        self, model_name: str, version: str
    ) -> ModelRecord:
        """Promote ``version`` to ``production`` within a single transaction.

        Steps:
          1. Verify the target ``(model_name, version)`` exists.
          2. Demote any current ``production`` version for this model to ``staging``.
          3. Set the target version to ``production``.
          4. Commit.

        Args:
            model_name: Model name to operate on.
            version:    Version to promote (e.g. ``"v2"``).

        Returns:
            The updated :class:`ModelRecord` with ``status="production"``.

        Raises:
            ValueError: No record found for ``(model_name, version)``.
        """
        with self._session() as session:
            # Verify target exists
            target = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == model_name,
                    ModelVersionORM.version == version,
                )
            ).scalar_one_or_none()

            if target is None:
                raise ValueError(
                    f"Model '{model_name}' version '{version}' not found in the registry."
                )

            # Demote current production (if any) to staging
            session.execute(
                update(ModelVersionORM)
                .where(
                    ModelVersionORM.model_name == model_name,
                    ModelVersionORM.status == STATUS_PRODUCTION,
                    ModelVersionORM.version != version,
                )
                .values(status=STATUS_STAGING)
            )

            # Promote target
            target.status = STATUS_PRODUCTION
            session.flush()
            return _orm_to_record(target)

    def archive(self, model_name: str, version: str) -> ModelRecord:
        """Set ``status="archived"`` for ``(model_name, version)``.

        Args:
            model_name: Model name.
            version:    Version to archive.

        Returns:
            The updated :class:`ModelRecord` with ``status="archived"``.

        Raises:
            ValueError: No record found for ``(model_name, version)``.
        """
        with self._session() as session:
            row = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == model_name,
                    ModelVersionORM.version == version,
                )
            ).scalar_one_or_none()

            if row is None:
                raise ValueError(
                    f"Model '{model_name}' version '{version}' not found in the registry."
                )

            row.status = STATUS_ARCHIVED
            session.flush()
            return _orm_to_record(row)


__all__ = ["ModelVersionPgRepository"]
