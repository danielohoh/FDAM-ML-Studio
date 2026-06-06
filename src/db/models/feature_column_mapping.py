"""SQLAlchemy ORM model for the ``feature_column_mappings`` table (Phase 6-B).

Each row records how a source CSV column (``source_column_name``) maps to
a standard feature name (``standard_feature_name``) defined in a
FeatureTemplate, optionally with a transform rule stored as JSON.

This enables "column name aliasing": a brand's CSV may call a column
``monthly_revenue_30d`` while the template expects ``sales_30d``.

No FK constraints — metadata separation policy.

Verification::

    >>> from src.db.models.feature_column_mapping import FeatureColumnMappingORM
    >>> FeatureColumnMappingORM.__tablename__
    'feature_column_mappings'
"""
from __future__ import annotations

from sqlalchemy import JSON, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class FeatureColumnMappingORM(TimestampMixin, Base):
    """ORM model for the ``feature_column_mappings`` table.

    Each row maps one source column in a specific dataset to a standard
    feature name defined in a feature template.
    """

    __tablename__ = "feature_column_mappings"

    # ── Primary key ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Template + dataset references (no FK) ─────────────────────────────
    template_id: Mapped[str] = mapped_column(
        String(64), nullable=False,
        doc=(
            "Template that defines the standard feature name. "
            "References feature_templates.template_id (no FK)."
        ),
    )
    dataset_id: Mapped[str | None] = mapped_column(
        String(20), nullable=True,
        doc=(
            "Dataset whose CSV this mapping applies to. "
            "References datasets.dataset_id (no FK). "
            "NULL means the mapping applies to any dataset using this template."
        ),
    )

    # ── Mapping definition ────────────────────────────────────────────────
    standard_feature_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc=(
            "The feature name as defined in the template. "
            "Example: 'sales_30d'."
        ),
    )
    source_column_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc=(
            "The column name as it appears in the source CSV. "
            "Example: 'monthly_revenue_30d'."
        ),
    )
    transform_rule: Mapped[dict | None] = mapped_column(
        JSON, nullable=True,
        doc=(
            "Optional transform specification in JSON. "
            "Example: {\"op\": \"divide\", \"by\": 1000} to convert KRW→K."
        ),
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_feature_column_mappings_template_id", "template_id"),
        Index("ix_feature_column_mappings_dataset_id", "dataset_id"),
        Index("ix_feature_column_mappings_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<FeatureColumnMappingORM template={self.template_id!r} "
            f"{self.source_column_name!r}→{self.standard_feature_name!r}>"
        )
