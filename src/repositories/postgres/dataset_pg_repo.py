"""PostgreSQL-backed DatasetRepository implementation (Phase 4-B).

Uses a **synchronous** SQLAlchemy engine so the interface matches the existing
Phase 1-3 call chain (no ``await`` required from callers).

The sync engine URL is derived from ``Settings.SYNC_DATABASE_URL``:
- SQLite:     ``sqlite:///./fdam_ml_dev.db``         (default, dev/tests)
- PostgreSQL: ``postgresql+psycopg2://user:pass@host/db``

Dataset IDs follow the same pattern as the JSON backend:
``ds_YYYYMMDD_NNNN`` (KST, sequence per calendar day).

Deduplication is enforced both at the DB level (UNIQUE constraint on
``file_hash``) and in application logic — an existing record is returned when
the same file is uploaded again.

Verification::

    >>> from src.repositories.postgres.dataset_pg_repo import DatasetPgRepository
    >>> from src.repositories.dataset_repo import DatasetRepository
    >>> import os; os.environ["SYNC_DATABASE_URL"] = "sqlite://"  # in-memory
    >>> isinstance(DatasetPgRepository(), DatasetRepository)
    True
"""
from __future__ import annotations

import hashlib
import logging
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from src.datasets.profiler import DatasetProfile
from src.datasets.registry import DatasetRecord
from src.db.base import Base
from src.db.models.dataset import DatasetORM

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))
_HASH_CHUNK = 8192


def _sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(_HASH_CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _orm_to_record(row: DatasetORM) -> DatasetRecord:
    """Convert a :class:`DatasetORM` row to a :class:`DatasetRecord` dataclass."""
    # created_at is stored as a timezone-aware datetime in PostgreSQL,
    # and as an offset-naive datetime in SQLite (server_default).
    # We normalise to an ISO 8601 string with KST offset for consistency
    # with the JSON backend.
    created_at = row.created_at
    if created_at is not None:
        if created_at.tzinfo is None:
            # SQLite returns naive datetime; treat as KST for display
            created_at = created_at.replace(tzinfo=_KST)
        created_at_str = created_at.astimezone(_KST).isoformat(timespec="seconds")
    else:
        created_at_str = datetime.now(_KST).isoformat(timespec="seconds")

    return DatasetRecord(
        dataset_id=row.dataset_id,
        dataset_name=row.dataset_name,
        source_type=row.source_type,
        source_path=row.source_path,
        original_filename=row.original_filename,
        file_hash=row.file_hash,
        row_count=row.row_count,
        column_count=row.column_count,
        schema_json=row.schema_json or {},
        missing_summary=row.missing_summary or {},
        created_at=created_at_str,
        created_by=row.created_by,
        workspace_id=row.workspace_id,
        company_id=row.company_id,
        brand_id=row.brand_id,
        dataset_type=row.dataset_type,
        model_type_code=row.model_type_code,
        template_id=row.template_id,
    )


def _next_dataset_id(session: Session) -> str:
    """Generate the next ds_YYYYMMDD_NNNN identifier using a DB query."""
    today = datetime.now(_KST).strftime("%Y%m%d")
    prefix = f"ds_{today}_"

    # Find the max sequence number for today by querying existing IDs
    stmt = (
        select(DatasetORM.dataset_id)
        .where(DatasetORM.dataset_id.like(f"{prefix}%"))
        .order_by(DatasetORM.dataset_id.desc())
        .limit(1)
    )
    result = session.execute(stmt).scalar_one_or_none()

    seq = 1
    if result is not None:
        with suppress(ValueError):
            seq = int(result[len(prefix):]) + 1

    return f"{prefix}{seq:04d}"


class DatasetPgRepository:
    """PostgreSQL-backed DatasetRepository.

    Creates a synchronous SQLAlchemy engine on instantiation from
    ``Settings.SYNC_DATABASE_URL`` (or the provided ``sync_url``).
    Tables are created automatically if they do not yet exist (useful for
    SQLite in tests; Alembic handles PostgreSQL schema management).

    Args:
        sync_url: Override the database URL. When ``None``, reads from
                  ``Settings.SYNC_DATABASE_URL``.
    """

    def __init__(self, sync_url: str | None = None) -> None:
        from src.config.settings import get_settings

        url = sync_url or get_settings().SYNC_DATABASE_URL
        connect_args = {"check_same_thread": False} if "sqlite" in url else {}
        self._engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        self._SessionLocal = sessionmaker(bind=self._engine, autoflush=False, autocommit=False)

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

    # ── DatasetRepository interface ───────────────────────────────────────

    def register(
        self,
        file_path: str | Path,
        dataset_name: str,
        profile: DatasetProfile,
        *,
        workspace_id: str | None = None,
        company_id: str | None = None,
        brand_id: str | None = None,
        dataset_type: str | None = None,
        model_type_code: str | None = None,
        template_id: str | None = None,
    ) -> DatasetRecord:
        """Register a CSV file in the PostgreSQL ``datasets`` table.

        Deduplication by SHA-256 hash: if the same file was uploaded before,
        the existing record is returned unchanged.
        """
        path = Path(file_path)
        file_hash = _sha256(path)

        with self._session() as session:
            # ── Dedup check ───────────────────────────────────────────────
            existing = session.execute(
                select(DatasetORM).where(DatasetORM.file_hash == file_hash)
            ).scalar_one_or_none()
            if existing is not None:
                return _orm_to_record(existing)

            # ── Insert new record ─────────────────────────────────────────
            dataset_id = _next_dataset_id(session)
            now_kst = datetime.now(_KST).isoformat(timespec="seconds")

            row = DatasetORM(
                dataset_id=dataset_id,
                dataset_name=dataset_name,
                source_type="csv",
                source_path=str(path),
                original_filename=path.name,
                file_hash=file_hash,
                row_count=profile.row_count,
                column_count=profile.column_count,
                schema_json=profile.schema_json,
                missing_summary=profile.missing_summary,
                created_by="local_user",
                workspace_id=workspace_id,
                company_id=company_id,
                brand_id=brand_id,
                dataset_type=dataset_type,
                model_type_code=model_type_code,
                template_id=template_id,
                # created_at is set by server_default (TimestampMixin)
            )
            session.add(row)

            try:
                session.flush()  # get the server-generated created_at
            except IntegrityError:
                # Race condition: another process inserted same hash
                session.rollback()
                dup = session.execute(
                    select(DatasetORM).where(DatasetORM.file_hash == file_hash)
                ).scalar_one()
                return _orm_to_record(dup)

            # Override created_at with the KST string for response consistency
            result = DatasetRecord(
                dataset_id=row.dataset_id,
                dataset_name=row.dataset_name,
                source_type=row.source_type,
                source_path=row.source_path,
                original_filename=row.original_filename,
                file_hash=row.file_hash,
                row_count=row.row_count,
                column_count=row.column_count,
                schema_json=row.schema_json or {},
                missing_summary=row.missing_summary or {},
                created_at=now_kst,
                created_by=row.created_by,
                workspace_id=workspace_id,
                company_id=company_id,
                brand_id=brand_id,
                dataset_type=dataset_type,
                model_type_code=model_type_code,
                template_id=template_id,
            )
            return result

    def get_by_id(self, dataset_id: str) -> DatasetRecord | None:
        """Return the :class:`DatasetRecord` for ``dataset_id``, or ``None``."""
        with self._session() as session:
            row = session.execute(
                select(DatasetORM).where(DatasetORM.dataset_id == dataset_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            return _orm_to_record(row)

    def list_all(self) -> list[DatasetRecord]:
        """Return all datasets ordered by ``dataset_id`` ascending (oldest first)."""
        with self._session() as session:
            rows = session.execute(
                select(DatasetORM).order_by(DatasetORM.dataset_id.asc())
            ).scalars().all()
            return [_orm_to_record(r) for r in rows]


__all__ = ["DatasetPgRepository"]
