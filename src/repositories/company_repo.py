"""CompanyRepository — SQLAlchemy-backed persistence for Company records (Phase 6-C).

Always uses the relational DB (SQLite local / PostgreSQL production).
No JSON-file backend — follows the same pattern as WorkspaceRepository.

Verification::

    >>> from src.repositories.company_repo import CompanyRepository
    >>> CompanyRepository.__name__
    'CompanyRepository'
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
from src.db.models.company import CompanyORM

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


def _orm_to_dict(row: CompanyORM) -> dict:
    created_at = row.created_at
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=_KST)
    return {
        "company_id": row.company_id,
        "company_name": row.company_name,
        "workspace_id": row.workspace_id,
        "business_type": row.business_type,
        "created_at": (created_at.astimezone(_KST).isoformat(timespec="seconds")
                       if created_at else datetime.now(_KST).isoformat(timespec="seconds")),
    }


class CompanyRepository:
    """Synchronous SQLAlchemy repository for the ``companies`` table."""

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

    def create(self, company_id: str, company_name: str,
                workspace_id: str | None = None,
                business_type: str | None = None) -> dict:
        """Insert a new company. Raises ValueError on duplicate company_id."""
        with self._session() as session:
            row = CompanyORM(
                company_id=company_id,
                company_name=company_name,
                workspace_id=workspace_id or "default",
                business_type=business_type,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"Company '{company_id}' already exists."
                ) from exc
            return _orm_to_dict(row)

    def get_by_id(self, company_id: str) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(CompanyORM).where(CompanyORM.company_id == company_id)
            ).scalar_one_or_none()
            return _orm_to_dict(row) if row else None

    def list_all(self, workspace_id: str | None = None) -> list[dict]:
        """Return companies, optionally filtered by workspace_id."""
        with self._session() as session:
            stmt = select(CompanyORM).order_by(CompanyORM.created_at.asc())
            if workspace_id is not None:
                stmt = stmt.where(CompanyORM.workspace_id == workspace_id)
            rows = session.execute(stmt).scalars().all()
            return [_orm_to_dict(r) for r in rows]

    def update(self, company_id: str, **fields: str | None) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(CompanyORM).where(CompanyORM.company_id == company_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            for key, val in fields.items():
                if val is not None and hasattr(row, key):
                    setattr(row, key, val)
            session.flush()
            return _orm_to_dict(row)


def get_company_repository(sync_url: str | None = None) -> CompanyRepository:
    return CompanyRepository(sync_url=sync_url)


__all__ = ["CompanyRepository", "get_company_repository"]
