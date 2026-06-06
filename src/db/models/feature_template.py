"""SQLAlchemy ORM model for the ``feature_templates`` table (Phase 6-B).

A FeatureTemplate defines the set of input features (columns), target column,
and ML task for a specific model type. Templates can be scoped globally,
to a specific company, or to a specific brand.

Scope types:
  - ``global``   — shared across all companies and brands
  - ``company``  — specific to one company_id
  - ``brand``    — specific to one brand_id
  - ``industry`` — shared across brands of the same industry_type

Feature items are stored in the related ``feature_template_items`` table.

No FK constraints to ``companies``, ``brands``, or ``model_types`` —
follows the metadata separation policy.

Verification::

    >>> from src.db.models.feature_template import FeatureTemplateORM
    >>> FeatureTemplateORM.__tablename__
    'feature_templates'
"""
from __future__ import annotations

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class FeatureTemplateORM(TimestampMixin, Base):
    """ORM model for the ``feature_templates`` table.

    Each row defines one reusable feature specification for model training.
    """

    __tablename__ = "feature_templates"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Business key ─────────────────────────────────────────────────────
    template_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True,
        doc="Human-readable template identifier. Example: 'tmpl_sales_drop_global_v1'.",
    )

    # ── Model type reference (no FK) ──────────────────────────────────────
    model_type_code: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc=(
            "Model type this template is designed for. "
            "References model_types.model_type_code (no FK)."
        ),
    )

    # ── ML task specification ─────────────────────────────────────────────
    task: Mapped[str] = mapped_column(
        String(20), nullable=False,
        doc="ML task type: 'classification' | 'regression' | 'anomaly'.",
    )
    target_column: Mapped[str | None] = mapped_column(
        String(255), nullable=True,
        doc="Target column name for supervised learning. NULL for anomaly detection.",
    )

    # ── Scope ─────────────────────────────────────────────────────────────
    scope_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="global",
        doc="Applicability scope: 'global' | 'company' | 'brand' | 'industry'.",
    )
    company_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Restricts template to this company when scope_type='company'.",
    )
    brand_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Restricts template to this brand when scope_type='brand'.",
    )

    # ── Display ───────────────────────────────────────────────────────────
    template_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Human-readable name. Example: '매출 하락 예측 템플릿'.",
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        doc="Optional description of what this template covers.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_feature_templates_model_type_code", "model_type_code"),
        Index("ix_feature_templates_scope_type", "scope_type"),
        Index("ix_feature_templates_company_id", "company_id"),
        Index("ix_feature_templates_brand_id", "brand_id"),
        Index("ix_feature_templates_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<FeatureTemplateORM {self.template_id!r} "
            f"type={self.model_type_code!r} scope={self.scope_type!r}>"
        )
