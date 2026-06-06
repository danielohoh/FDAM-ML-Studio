"""PostgreSQL-backed TrainingJobRepository implementation (Phase 4-C).

Uses a **synchronous** SQLAlchemy engine so the interface matches the existing
Phase 1-3 call chain (no ``await`` required from callers).

Job IDs follow the same pattern as the JSON backend:
``tj_YYYYMMDD_NNNN`` (KST, sequence per calendar day).

Note on datetime handling:
    ``TrainingJobRecord.started_at`` / ``finished_at`` are ISO 8601 strings
    (or None) in the dataclass, but the ORM stores them as ``datetime`` objects.
    This repository converts ISO strings to/from datetime on read and write.

Note on FK enforcement:
    The ``training_jobs.dataset_id`` column has a FK to ``datasets.dataset_id``.
    SQLite (used for testing) does NOT enforce FK constraints by default, so
    test isolation does not require pre-inserting a dataset row.

Verification::

    >>> from src.repositories.postgres.training_job_pg_repo import TrainingJobPgRepository
    >>> from src.repositories.training_job_repo import TrainingJobRepository
    >>> import os; os.environ["SYNC_DATABASE_URL"] = "sqlite://"
    >>> isinstance(TrainingJobPgRepository(), TrainingJobRepository)
    True
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.config.constants import JOB_PENDING
from src.db.base import Base
from src.db.models.training_job import TrainingJobORM
from src.jobs.job_registry import TrainingJobRecord

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))

# Fields that are stored as datetime in the ORM but as ISO string in the record
_DATETIME_FIELDS = frozenset({"started_at", "finished_at"})


def _iso_to_dt(value: str | None) -> datetime | None:
    """Parse an ISO 8601 string (with or without TZ) to a timezone-aware datetime."""
    if value is None:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_KST)
    return dt


def _dt_to_iso(value: datetime | None) -> str | None:
    """Convert a datetime to an ISO 8601 KST string, or return None."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=_KST)
    return value.astimezone(_KST).isoformat(timespec="seconds")


def _orm_to_record(row: TrainingJobORM) -> TrainingJobRecord:
    """Convert a :class:`TrainingJobORM` row to a :class:`TrainingJobRecord` dataclass."""
    created_at = row.created_at
    if created_at is not None:
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=_KST)
        created_at_str = created_at.astimezone(_KST).isoformat(timespec="seconds")
    else:
        created_at_str = datetime.now(_KST).isoformat(timespec="seconds")

    return TrainingJobRecord(
        job_id=row.job_id,
        dataset_id=row.dataset_id,
        model_name=row.model_name,
        task=row.task,
        target=row.target,
        selected_models=list(row.selected_models or []),
        primary_metric=row.primary_metric,
        threshold=float(row.threshold),
        promote=bool(row.promote),
        status=row.status,
        created_at=created_at_str,
        started_at=_dt_to_iso(row.started_at),
        finished_at=_dt_to_iso(row.finished_at),
        error_message=row.error_message,
        result_model_name=row.result_model_name,
        result_version=row.result_version,
        metrics_summary=dict(row.metrics_summary) if row.metrics_summary else None,
        workspace_id=row.workspace_id,
        company_id=row.company_id,
        brand_id=row.brand_id,
        model_type_code=row.model_type_code,
        template_id=row.template_id,
    )


def _next_job_id(session: Session) -> str:
    """Generate the next tj_YYYYMMDD_NNNN identifier using a DB query."""
    today = datetime.now(_KST).strftime("%Y%m%d")
    prefix = f"tj_{today}_"

    stmt = (
        select(TrainingJobORM.job_id)
        .where(TrainingJobORM.job_id.like(f"{prefix}%"))
        .order_by(TrainingJobORM.job_id.desc())
        .limit(1)
    )
    result = session.execute(stmt).scalar_one_or_none()

    seq = 1
    if result is not None:
        with suppress(ValueError):
            seq = int(result[len(prefix):]) + 1

    return f"{prefix}{seq:04d}"


class TrainingJobPgRepository:
    """PostgreSQL-backed TrainingJobRepository.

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

    # ── TrainingJobRepository interface ──────────────────────────────────

    def create_job(
        self,
        *,
        dataset_id: str,
        model_name: str,
        task: str,
        target: str | None,
        selected_models: list[str],
        primary_metric: str | None,
        threshold: float,
        promote: bool,
        workspace_id: str | None = None,
        company_id: str | None = None,
        brand_id: str | None = None,
        model_type_code: str | None = None,
        template_id: str | None = None,
    ) -> TrainingJobRecord:
        """Insert a new training job row with ``status="pending"``."""
        with self._session() as session:
            job_id = _next_job_id(session)
            now_kst = datetime.now(_KST).isoformat(timespec="seconds")

            row = TrainingJobORM(
                job_id=job_id,
                dataset_id=dataset_id,
                model_name=model_name,
                task=task,
                target=target,
                selected_models=list(selected_models),
                primary_metric=primary_metric,
                threshold=threshold,
                promote=promote,
                status=JOB_PENDING,
                workspace_id=workspace_id,
                company_id=company_id,
                brand_id=brand_id,
                model_type_code=model_type_code,
                template_id=template_id,
            )
            session.add(row)
            session.flush()

            # Build record before session closes
            return TrainingJobRecord(
                job_id=row.job_id,
                dataset_id=row.dataset_id,
                model_name=row.model_name,
                task=row.task,
                target=row.target,
                selected_models=list(row.selected_models or []),
                primary_metric=row.primary_metric,
                threshold=float(row.threshold),
                promote=bool(row.promote),
                status=row.status,
                created_at=now_kst,
                started_at=None,
                finished_at=None,
                error_message=None,
                result_model_name=None,
                result_version=None,
                metrics_summary=None,
                workspace_id=workspace_id,
                company_id=company_id,
                brand_id=brand_id,
                model_type_code=model_type_code,
                template_id=template_id,
            )

    def update_job(self, job_id: str, **patch: Any) -> TrainingJobRecord:
        """Apply ``patch`` fields to an existing training job row.

        ISO 8601 string values for ``started_at`` / ``finished_at`` are
        automatically converted to ``datetime`` objects for ORM storage.
        """
        with self._session() as session:
            row = session.execute(
                select(TrainingJobORM).where(TrainingJobORM.job_id == job_id)
            ).scalar_one_or_none()
            if row is None:
                raise KeyError(f"Training job '{job_id}' not found.")

            for field_name, value in patch.items():
                if field_name in _DATETIME_FIELDS:
                    value = _iso_to_dt(value)
                setattr(row, field_name, value)

            session.flush()
            return _orm_to_record(row)

    def get_by_id(self, job_id: str) -> TrainingJobRecord | None:
        """Return the :class:`TrainingJobRecord` for ``job_id``, or ``None``."""
        with self._session() as session:
            row = session.execute(
                select(TrainingJobORM).where(TrainingJobORM.job_id == job_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            return _orm_to_record(row)

    def list_all(self, *, newest_first: bool = True) -> list[TrainingJobRecord]:
        """Return all training jobs ordered by ``job_id``."""
        with self._session() as session:
            stmt = select(TrainingJobORM).order_by(
                TrainingJobORM.job_id.desc()
                if newest_first
                else TrainingJobORM.job_id.asc()
            )
            rows = session.execute(stmt).scalars().all()
            return [_orm_to_record(r) for r in rows]


__all__ = ["TrainingJobPgRepository"]
