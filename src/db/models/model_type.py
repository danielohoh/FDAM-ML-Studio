"""SQLAlchemy ORM model for the ``model_types`` table (Phase 6-B).

A ModelType is a master-code table that describes the business purpose of
a machine-learning model (e.g. "sales_drop_prediction", "procurement_risk").

Seed records are inserted by the Phase 6-B Alembic migration:
  - sales_drop_prediction  (매출 하락 예측)
  - procurement_risk       (사입 리스크 예측)
  - qscv_risk              (QSCV 리스크 예측)
  - sales_forecast         (매출 예측)
  - closure_risk           (폐점 리스크 예측)

Verification::

    >>> from src.db.models.model_type import ModelTypeORM
    >>> ModelTypeORM.__tablename__
    'model_types'
"""
from __future__ import annotations

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class ModelTypeORM(TimestampMixin, Base):
    """ORM model for the ``model_types`` table.

    Each row defines one business-level model type used across all workspaces.
    """

    __tablename__ = "model_types"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Business key ─────────────────────────────────────────────────────
    model_type_code: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True,
        doc=(
            "Stable code for the model type. "
            "Example: 'sales_drop_prediction', 'procurement_risk'."
        ),
    )

    # ── Display / documentation ───────────────────────────────────────────
    model_type_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Korean display name. Example: '매출 하락 예측'.",
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        doc="Optional description of what this model type predicts.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_model_types_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<ModelTypeORM {self.model_type_code!r} name={self.model_type_name!r}>"
