"""SQLAlchemy ORM model for the ``feature_template_items`` table (Phase 6-B).

Each row describes one feature column within a FeatureTemplate: its name,
role (numeric/categorical/exclude), whether it is required, and sort order.

No FK constraint to ``feature_templates`` — follows the metadata separation
policy. The ``template_id`` column is used for application-level joins.

Verification::

    >>> from src.db.models.feature_template_item import FeatureTemplateItemORM
    >>> FeatureTemplateItemORM.__tablename__
    'feature_template_items'
"""
from __future__ import annotations

from sqlalchemy import Boolean, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class FeatureTemplateItemORM(TimestampMixin, Base):
    """ORM model for the ``feature_template_items`` table.

    Each row defines one column (feature) within a feature template.
    """

    __tablename__ = "feature_template_items"

    # ── Primary key ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Template reference (no FK) ────────────────────────────────────────
    template_id: Mapped[str] = mapped_column(
        String(64), nullable=False,
        doc=(
            "Parent template identifier. "
            "References feature_templates.template_id (no FK)."
        ),
    )

    # ── Feature specification ─────────────────────────────────────────────
    feature_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Column name in the training CSV. Example: 'sales_30d', 'qscv_score'.",
    )
    feature_group: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc=(
            "Logical grouping for display. "
            "Example: 'sales', 'qscv', 'store_profile'."
        ),
    )
    feature_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        doc="Expected dtype hint: 'numeric' | 'categorical' | 'exclude' | 'target'.",
    )
    required_yn: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        doc="Whether this feature must be present in the uploaded CSV.",
    )
    default_value: Mapped[str | None] = mapped_column(
        String(255), nullable=True,
        doc="Default fill value when the feature is missing (as a string).",
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        doc="Optional description of what this feature represents.",
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        doc="Display order within the template (ascending).",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_feature_template_items_template_id", "template_id"),
        Index("ix_feature_template_items_feature_name", "feature_name"),
        Index("ix_feature_template_items_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<FeatureTemplateItemORM template={self.template_id!r} "
            f"feature={self.feature_name!r} required={self.required_yn}>"
        )
