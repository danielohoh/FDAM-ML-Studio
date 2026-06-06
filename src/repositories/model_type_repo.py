"""ModelTypeRepository — SQLAlchemy-backed persistence for ModelType records (Phase 6-C).

ModelType is a master-code table. Always uses the relational DB.
No JSON-file backend.

Verification::

    >>> from src.repositories.model_type_repo import ModelTypeRepository
    >>> ModelTypeRepository.__name__
    'ModelTypeRepository'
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
from src.db.models.model_type import ModelTypeORM

logger = logging.getLogger(__name__)
_KST = timezone(timedelta(hours=9))


def _orm_to_dict(row: ModelTypeORM) -> dict:
    created_at = row.created_at
    if created_at is not None and created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=_KST)
    return {
        "model_type_code": row.model_type_code,
        "model_type_name": row.model_type_name,
        "description": row.description,
        "created_at": (created_at.astimezone(_KST).isoformat(timespec="seconds")
                       if created_at else datetime.now(_KST).isoformat(timespec="seconds")),
    }


class ModelTypeRepository:
    """Synchronous SQLAlchemy repository for the ``model_types`` table."""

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

    def create(self, model_type_code: str, model_type_name: str,
                description: str | None = None) -> dict:
        """Insert a new model type. Raises ValueError on duplicate model_type_code."""
        with self._session() as session:
            row = ModelTypeORM(
                model_type_code=model_type_code,
                model_type_name=model_type_name,
                description=description,
            )
            session.add(row)
            try:
                session.flush()
            except IntegrityError as exc:
                raise ValueError(
                    f"ModelType code '{model_type_code}' already exists."
                ) from exc
            return _orm_to_dict(row)

    def get_by_code(self, model_type_code: str) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(ModelTypeORM).where(ModelTypeORM.model_type_code == model_type_code)
            ).scalar_one_or_none()
            return _orm_to_dict(row) if row else None

    def list_all(self) -> list[dict]:
        with self._session() as session:
            rows = session.execute(
                select(ModelTypeORM).order_by(ModelTypeORM.model_type_code.asc())
            ).scalars().all()
            return [_orm_to_dict(r) for r in rows]

    def update(self, model_type_code: str, **fields: str | None) -> dict | None:
        with self._session() as session:
            row = session.execute(
                select(ModelTypeORM).where(ModelTypeORM.model_type_code == model_type_code)
            ).scalar_one_or_none()
            if row is None:
                return None
            for key, val in fields.items():
                if val is not None and hasattr(row, key):
                    setattr(row, key, val)
            session.flush()
            return _orm_to_dict(row)


def get_model_type_repository(sync_url: str | None = None) -> ModelTypeRepository:
    return ModelTypeRepository(sync_url=sync_url)


__all__ = ["ModelTypeRepository", "get_model_type_repository"]
