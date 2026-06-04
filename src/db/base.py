"""SQLAlchemy declarative base and shared mixins for FDAM ML Studio ORM models.

All ORM model classes in ``src.db.models`` should inherit from :class:`Base`.
The :class:`TimestampMixin` provides ``created_at`` managed automatically by
the DB server default.

``pk_bigint`` is a portable primary key type that uses ``BIGINT`` on PostgreSQL
and ``INTEGER`` on SQLite (SQLite integers are always 64-bit, but the literal
keyword ``INTEGER`` is required for autoincrement to work on SQLite).

Verification::

    >>> from src.db.base import Base, TimestampMixin
    >>> Base.__name__
    'Base'
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared declarative base for all FDAM ML Studio ORM models.

    All tables in the schema derive from this base, so ``Base.metadata``
    holds the complete table graph for Alembic autogenerate.
    """


class TimestampMixin:
    """Mixin that adds a ``created_at`` column managed by the DB server.

    The column uses ``server_default=func.now()`` so inserting a row without
    an explicit ``created_at`` value will have the DB fill it in. This is
    timezone-aware (``TIMESTAMPTZ`` on PostgreSQL, ``DATETIME`` on SQLite).
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Timestamp of record creation (set by DB server, KST-compatible).",
    )


# ── Portable BIGINT PK type ───────────────────────────────────────────────────
# SQLite only auto-increments INTEGER PRIMARY KEY (not BIGINT / BIGINTEGER).
# This variant uses the correct type per dialect while keeping BIGINT on PG.
pk_bigint = BigInteger().with_variant(Integer(), "sqlite")


__all__ = ["Base", "TimestampMixin", "pk_bigint"]
