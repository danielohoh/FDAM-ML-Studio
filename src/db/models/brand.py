"""SQLAlchemy ORM model for the ``brands`` table (Phase 6-B).

A Brand represents a franchise brand that is owned by a Company.
Each brand may have its own Feature Templates and Required Items,
reflecting the fact that business rules (e.g. menu composition, QSCV criteria)
differ between brands even within the same headquarters.

No FK constraint to ``companies`` — follows the metadata separation policy.

Verification::

    >>> from src.db.models.brand import BrandORM
    >>> BrandORM.__tablename__
    'brands'
"""
from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class BrandORM(TimestampMixin, Base):
    """ORM model for the ``brands`` table.

    Each row represents one franchise brand scoped under a company.
    """

    __tablename__ = "brands"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Business key ─────────────────────────────────────────────────────
    brand_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True,
        doc="Human-readable brand identifier. Example: 'demo_brand', 'B001'.",
    )

    # ── Parent references (no FK — metadata separation policy) ────────────
    company_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Owning company identifier. References companies.company_id (no FK).",
    )
    workspace_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Owning workspace identifier. Denormalised for fast filtering.",
    )

    # ── Brand identity ────────────────────────────────────────────────────
    brand_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Display name for the brand. Example: '데모 브랜드', 'A치킨'.",
    )
    industry_type: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc="Industry category. Example: 'chicken', 'coffee', 'meat'.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_brands_company_id", "company_id"),
        Index("ix_brands_workspace_id", "workspace_id"),
        Index("ix_brands_brand_name", "brand_name"),
        Index("ix_brands_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<BrandORM {self.brand_id!r} name={self.brand_name!r}>"
