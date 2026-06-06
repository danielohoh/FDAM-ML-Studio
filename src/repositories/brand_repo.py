"""BrandRepository — SQLAlchemy-backed persistence for Brand records (Phase 6-C).

Always uses the relational DB. No JSON-file backend.

Verification::

    >>> from src.repositories.brand_repo import BrandRepository
    >>> BrandRepository.__name__
    'BrandRepository'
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
from src.db.models.brand import BrandORM

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


def _orm_to_dict(row: BrandORM) -> dict:
    created_at = row.created_at
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=_KST)
    return {
        "brand_id": row.brand_id,
        "company_id": row.company_id,
        "workspace_id": row.workspace_id,
        "brand_name": row.brand_name,
        "industry_type": row.industry_type,
        "created_at": (created_at.astimezone(_KST).isoformat(timespec="seconds")
                       if created_at else datetime.now(_KST).isoformat(timespec="seconds")),
    }


class BrandRepository:
    """Synchronous SQLAlchemy repository for the ``brands`` table."""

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

    def create(self, brand_id: str, company_id: str, brand_name: str,
                industry_type: str | None = None,
                workspace_id: str | None = None) -> dict:
        """Insert a new brand. Raises ValueError on duplicate brand_id."""
        with self._session() as session:
            row = BrandORM(
                brand_id=brand_id,
                company_id=company_id,
                workspace_id=workspace_id or "default",
                brand_name=brand_name,
                industry_type=industry_type,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"Brand '{brand_id}' already exists."
                ) from exc
            return _orm_to_dict(row)

    def get_by_id(self, brand_id: str) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(BrandORM).where(BrandORM.brand_id == brand_id)
            ).scalar_one_or_none()
            return _orm_to_dict(row) if row else None

    def list_by_company(self, company_id: str) -> list[dict]:
        """Return brands scoped to a company, oldest first."""
        with self._session() as session:
            rows = session.execute(
                select(BrandORM)
                .where(BrandORM.company_id == company_id)
                .order_by(BrandORM.created_at.asc())
            ).scalars().all()
            return [_orm_to_dict(r) for r in rows]

    def list_all(self) -> list[dict]:
        with self._session() as session:
            rows = session.execute(
                select(BrandORM).order_by(BrandORM.created_at.asc())
            ).scalars().all()
            return [_orm_to_dict(r) for r in rows]

    def update(self, brand_id: str, **fields: str | None) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(BrandORM).where(BrandORM.brand_id == brand_id)
            ).scalar_one_or_none()
            if row is None:
                return None
            for key, val in fields.items():
                if val is not None and hasattr(row, key):
                    setattr(row, key, val)
            session.flush()
            return _orm_to_dict(row)


def get_brand_repository(sync_url: str | None = None) -> BrandRepository:
    return BrandRepository(sync_url=sync_url)


__all__ = ["BrandRepository", "get_brand_repository"]
