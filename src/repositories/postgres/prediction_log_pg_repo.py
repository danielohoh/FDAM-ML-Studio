"""PostgreSQL-backed PredictionLogRepository implementation (Phase 4-E).

Uses a **synchronous** SQLAlchemy engine so the interface matches the existing
Phase 1-3 call chain (no ``await`` required from callers).

Key design decisions:
- ``prediction_logs`` is **append-only**: no UPDATE or DELETE operations.
- ``request_id`` (VARCHAR 40) is the unique business key.
- The original input is NOT stored — only ``input_hash`` (SHA-256[:16]) is kept
  to trace calls without retaining potentially sensitive data.
- ``prediction`` is NUMERIC(15,8) to accommodate both int labels (0, 1, -1)
  and float regression values in the same column.
- No FK to ``model_versions`` — logs must survive model archival/deletion.
- ``predicted_at`` uses the ORM server_default so the DB clock governs
  insertion timestamps; the ``PredictionLogEntry.predicted_at`` string is used
  for the ORM explicit insert to keep KST-formatted strings consistent.

Verification::

    >>> from src.repositories.postgres.prediction_log_pg_repo import PredictionLogPgRepository
    >>> from src.repositories.prediction_log_repo import PredictionLogRepository
    >>> import os; os.environ["SYNC_DATABASE_URL"] = "sqlite://"
    >>> isinstance(PredictionLogPgRepository(), PredictionLogRepository)
    True
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from src.db.base import Base
from src.db.models.prediction_log import PredictionLogORM
from src.serving.prediction_logger import PredictionLogEntry

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))


def _orm_to_entry(row: PredictionLogORM) -> PredictionLogEntry:
    """Convert a :class:`PredictionLogORM` row to a :class:`PredictionLogEntry`."""
    predicted_at = row.predicted_at
    if predicted_at is not None:
        if predicted_at.tzinfo is None:
            predicted_at = predicted_at.replace(tzinfo=_KST)
        predicted_at_str = predicted_at.astimezone(_KST).isoformat(timespec="seconds")
    else:
        predicted_at_str = datetime.now(_KST).isoformat(timespec="seconds")

    # prediction is stored as NUMERIC(15,8); convert to int when it is a
    # whole number (classification labels), otherwise keep as float.
    raw_prediction = float(row.prediction) if row.prediction is not None else 0.0
    prediction = int(raw_prediction) if raw_prediction == int(raw_prediction) else raw_prediction

    return PredictionLogEntry(
        request_id=row.request_id,
        model_name=row.model_name,
        version=row.version,
        input_hash=row.input_hash,
        prediction=prediction,
        probability=float(row.probability) if row.probability is not None else None,
        score=float(row.score) if row.score is not None else None,
        predicted_at=predicted_at_str,
        caller=row.caller,
        latency_ms=float(row.latency_ms) if row.latency_ms is not None else 0.0,
    )


class PredictionLogPgRepository:
    """PostgreSQL-backed PredictionLogRepository.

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

    # ── PredictionLogRepository interface ────────────────────────────────

    def append(self, entry: PredictionLogEntry) -> None:
        """Insert ``entry`` as a new row in the ``prediction_logs`` table.

        The original input is not stored — only ``input_hash`` is persisted.
        """
        with self._session() as session:
            row = PredictionLogORM(
                request_id=entry.request_id,
                model_name=entry.model_name,
                version=entry.version,
                input_hash=entry.input_hash,
                prediction=float(entry.prediction) if entry.prediction is not None else 0.0,
                probability=float(entry.probability) if entry.probability is not None else None,
                score=float(entry.score) if entry.score is not None else None,
                caller=entry.caller,
                latency_ms=float(entry.latency_ms),
                # predicted_at: let the DB server_default fill it in;
                # no explicit value so the ORM uses func.now().
            )
            session.add(row)

    def list_all(
        self,
        limit: int | None = None,
        newest_first: bool = True,
    ) -> list[PredictionLogEntry]:
        """Return prediction log entries ordered by insert-time (``id``).

        Uses ``id`` rather than ``predicted_at`` for stable ordering when
        multiple rows share the same sub-second timestamp (especially in tests).
        """
        with self._session() as session:
            stmt = select(PredictionLogORM).order_by(
                PredictionLogORM.id.desc() if newest_first else PredictionLogORM.id.asc()
            )
            if limit is not None:
                stmt = stmt.limit(limit)
            rows = session.execute(stmt).scalars().all()
            return [_orm_to_entry(r) for r in rows]

    def get_by_request_id(self, request_id: str) -> PredictionLogEntry | None:
        """Return the :class:`PredictionLogEntry` for ``request_id``, or ``None``."""
        with self._session() as session:
            row = session.execute(
                select(PredictionLogORM).where(
                    PredictionLogORM.request_id == request_id
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            return _orm_to_entry(row)


__all__ = ["PredictionLogPgRepository"]
