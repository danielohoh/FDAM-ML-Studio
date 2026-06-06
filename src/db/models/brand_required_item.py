"""SQLAlchemy ORM model for the ``brand_required_items`` table (Phase 6-B).

Each row defines a mandatory ingredient or SKU that a given brand must
purchase from the franchisor's logistics system. This data supports the
procurement-risk (사입 리스크) detection model by identifying which items
are "required" for a brand and therefore suspicious if absent in purchase records.

Example items:
  - 닭고기, 튀김유, 치킨무, 포장박스  (chicken brand)
  - 원두, 우유, 시럽, 컵, 얼음컵     (coffee brand)

No FK constraints — metadata separation policy.

Verification::

    >>> from src.db.models.brand_required_item import BrandRequiredItemORM
    >>> BrandRequiredItemORM.__tablename__
    'brand_required_items'
"""
from __future__ import annotations

from sqlalchemy import Boolean, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class BrandRequiredItemORM(TimestampMixin, Base):
    """ORM model for the ``brand_required_items`` table.

    Each row defines one required purchase item for a specific brand.
    Used in procurement-risk feature engineering (Phase 6-H).
    """

    __tablename__ = "brand_required_items"

    # ── Primary key ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Scope references (no FK) ──────────────────────────────────────────
    company_id: Mapped[str] = mapped_column(
        String(64), nullable=False,
        doc="Owning company. References companies.company_id (no FK).",
    )
    brand_id: Mapped[str] = mapped_column(
        String(64), nullable=False,
        doc="Owning brand. References brands.brand_id (no FK).",
    )

    # ── Item definition ───────────────────────────────────────────────────
    item_code: Mapped[str] = mapped_column(
        String(100), nullable=False,
        doc="Logistics SKU or item code. Example: 'CHKN-001'.",
    )
    item_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Human-readable item name. Example: '닭고기'.",
    )
    item_role: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc=(
            "Role of this item in the brand's operations. "
            "Example: 'main_ingredient' | 'sub_ingredient' | 'packaging' | "
            "'sauce' | 'beverage' | 'etc'."
        ),
    )
    required_yn: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True,
        doc=(
            "Whether this item is mandatory (True) or optional (False) "
            "for the brand's regular operations."
        ),
    )
    unit: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        doc="Unit of purchase. Example: 'kg', 'box', 'L'.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_brand_required_items_brand_id", "brand_id"),
        Index("ix_brand_required_items_company_id", "company_id"),
        Index("ix_brand_required_items_company_brand", "company_id", "brand_id"),
        Index("ix_brand_required_items_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<BrandRequiredItemORM brand={self.brand_id!r} "
            f"item={self.item_code!r} name={self.item_name!r}>"
        )
