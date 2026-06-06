"""WorkspaceRepository — SQLAlchemy-backed persistence for Workspace records (Phase 6-C).

Unlike the Phase 4 repositories (which support both JSON and PostgreSQL backends
via STORAGE_BACKEND), the Phase 6-C entities (Workspace, Company, Brand, ModelType)
are **always** stored in the relational database. There is no JSON-file backend for
these entities.

The synchronous SQLAlchemy engine pattern follows
:class:`~src.repositories.postgres.dataset_pg_repo.DatasetPgRepository` exactly.
SQLite is used in local development and tests; Alembic manages schema on PostgreSQL.

Verification::

    >>> from src.repositories.workspace_repo import WorkspaceRepository
    >>> WorkspaceRepository.__name__
    'WorkspaceRepository'
"""
from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from src.db.base import Base
from src.db.models.workspace import WorkspaceORM

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


def _orm_to_dict(row: WorkspaceORM) -> dict:
    """Convert WorkspaceORM to a plain dict for API responses."""
    created_at = row.created_at
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=_KST)
    return {
        "workspace_id": row.workspace_id,
        "workspace_name": row.workspace_name,
        "description": row.description,
        "created_at": (created_at.astimezone(_KST).isoformat(timespec="seconds")
                       if created_at else datetime.now(_KST).isoformat(timespec="seconds")),
    }


class WorkspaceRepository:
    """Synchronous SQLAlchemy repository for the ``workspaces`` table.

    Args:
        sync_url: Override ``Settings.SYNC_DATABASE_URL``. Useful in tests.
    """

    def __init__(self, sync_url: str | None = None) -> None:
        from src.config.settings import get_settings

        url = sync_url or get_settings().SYNC_DATABASE_URL
        connect_args = {"check_same_thread": False} if "sqlite" in url else {}
        self._engine = create_engine(url, connect_args=connect_args, pool_pre_ping=True)
        self._SessionLocal = sessionmaker(bind=self._engine, autoflush=False, autocommit=False)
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

    def create(self, workspace_id: str, workspace_name: str,
                description: str | None = None) -> dict:
        """Insert a new workspace. Raises ValueError on duplicate workspace_id."""
        with self._session() as session:
            row = WorkspaceORM(
                workspace_id=workspace_id,
                workspace_name=workspace_name,
                description=description,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"Workspace '{workspace_id}' already exists."
                ) from exc
            return _orm_to_dict(row)

    def get_by_id(self, workspace_id: str) -> dict | None:
        """Return workspace dict or None."""
        with self._session() as session:
            row = session.execute(
                select(WorkspaceORM).where(WorkspaceORM.workspace_id == workspace_id)
            ).scalar_one_or_none()
            return _orm_to_dict(row) if row else None

    def list_all(self) -> list[dict]:
        """Return all workspaces ordered by creation time (oldest first)."""
        with self._session() as session:
            rows = session.execute(
                select(WorkspaceORM).order_by(WorkspaceORM.created_at.asc())
            ).scalars().all()
            return [_orm_to_dict(r) for r in rows]

    def update(self, workspace_id: str, **fields: str | None) -> dict | None:
        """Update mutable fields. Returns updated dict or None if not found."""
        with self._session() as session:
            row = session.execute(
                select(WorkspaceORM).where(WorkspaceORM.workspace_id == workspace_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            for key, val in fields.items():
                if val is not None and hasattr(row, key):
                    setattr(row, key, val)
            session.flush()
            return _orm_to_dict(row)

    def delete(self, workspace_id: str) -> bool:
        """Delete workspace. Returns True if deleted, False if not found."""
        with self._session() as session:
            row = session.execute(
                select(WorkspaceORM).where(WorkspaceORM.workspace_id == workspace_id)
            ).scalar_one_or_none()
            if row is None:
                return False
            session.delete(row)
            return True


def get_workspace_repository(sync_url: str | None = None) -> WorkspaceRepository:
    """Return a WorkspaceRepository instance."""
    return WorkspaceRepository(sync_url=sync_url)


__all__ = ["WorkspaceRepository", "get_workspace_repository"]
