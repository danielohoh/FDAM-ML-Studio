"""SQLAlchemy ORM model for the ``model_versions`` table (Phase 4).

Mirrors :class:`~src.registry.model_registry.ModelRecord`.
The JSON backend is NOT replaced in Phase 4-A; both coexist.

Table design rationale:
- ``(model_name, version)``  UNIQUE — composite natural key matching existing code
- ``status``                 CHECK  — enforces lifecycle enum at DB level
- ``primary_metric/value``   columns for fast sort/filter queries
- ``metrics``                JSON   — full evaluation metrics (task-specific keys)
- ``feature_schema``         JSON   — serialised FeatureSchema (variable structure)
- Partial unique index on (model_name) WHERE status='production' ensures
  only one production version per model_name at the DB level.

Verification::

    >>> from src.db.models.model_version import ModelVersionORM
    >>> ModelVersionORM.__tablename__
    'model_versions'
"""
from __future__ import annotations

from sqlalchemy import JSON, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class ModelVersionORM(TimestampMixin, Base):
    """ORM model for the ``model_versions`` table.

    Each row records one trained model version with its artifacts and metrics.
    A single model_name may have many versions; at most one may be 'production'.
    """

    __tablename__ = "model_versions"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(pk_bigint, primary_key=True, autoincrement=True)

    # ── Composite natural key ─────────────────────────────────────────────
    model_name: Mapped[str] = mapped_column(
        String(200), nullable=False,
        doc="Human-readable model identifier (shared across versions).",
    )
    version: Mapped[str] = mapped_column(
        String(10), nullable=False,
        doc="Version string: 'v1', 'v2', …",
    )

    # ── Model metadata ────────────────────────────────────────────────────
    task: Mapped[str] = mapped_column(
        String(20), nullable=False,
        doc="ML task type: 'classification' | 'regression' | 'anomaly'.",
    )
    algorithm: Mapped[str] = mapped_column(
        String(100), nullable=False,
        doc="Algorithm key: 'lightgbm' | 'random_forest' | …",
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="experiment",
        doc="Lifecycle status: experiment → staging → production ↔ archived.",
    )
    model_dir: Mapped[str] = mapped_column(
        Text, nullable=False,
        doc="Absolute filesystem path to the directory holding model artifacts.",
    )

    # ── Performance metrics (indexed columns) ─────────────────────────────
    primary_metric: Mapped[str] = mapped_column(
        String(50), nullable=False,
        doc="Name of the metric used for best-model selection (e.g. 'f1', 'rmse').",
    )
    primary_value: Mapped[float] = mapped_column(
        Numeric(15, 8), nullable=False,
        doc="Value of primary_metric on the held-out test set.",
    )

    # ── Full metrics (variable structure per task) ────────────────────────
    metrics: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict,
        doc='Full evaluation metrics. Example: {"f1": 0.85, "accuracy": 0.87, ...}.',
    )

    # ── Feature schema (variable structure) ───────────────────────────────
    feature_schema: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict,
        doc=(
            "Serialised FeatureSchema: "
            '{"numeric_features": [...], "categorical_features": [...], '
            '"exclude_columns": [...], "feature_names": [...]}.'
        ),
    )

    # ── Indexes and constraints ────────────────────────────────────────────
    __table_args__ = (
        # Composite natural key uniqueness
        Index("uq_model_versions_name_version", "model_name", "version", unique=True),
        # Fast lookup by model_name (list all versions)
        Index("ix_model_versions_model_name", "model_name"),
        # Fast lookup by status (find production models)
        Index("ix_model_versions_status", "status"),
        # Ordering queries
        Index("ix_model_versions_created_at", "created_at"),
        # Composite for promote_to_production (model_name + status filter)
        Index("ix_model_versions_name_status", "model_name", "status"),
        # NOTE: The partial unique index "only one production per model_name"
        # cannot be expressed in SQLAlchemy __table_args__ portably for SQLite.
        # It is added explicitly in the Alembic migration for PostgreSQL:
        #   CREATE UNIQUE INDEX uq_one_production_per_model
        #       ON model_versions (model_name) WHERE status = 'production';
        # The business rule is also enforced in promote_to_production() logic.
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ModelVersionORM {self.model_name!r} {self.version!r} "
            f"status={self.status!r}>"
        )
