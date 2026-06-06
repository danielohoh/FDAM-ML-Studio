"""SQLAlchemy ORM model for the ``model_versions`` table (Phase 4 / Phase 6-B).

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

    # ── Phase 6-B: Workspace / Company / Brand context (all nullable) ─────
    workspace_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc=(
            "Workspace this model version belongs to. "
            "NULL for models created before Phase 6-B (treated as 'default')."
        ),
    )
    company_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Company that trained this model. No FK — metadata separation.",
    )
    brand_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Brand this model was trained for. No FK — metadata separation.",
    )
    model_type_code: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc=(
            "Business model type. "
            "References model_types.model_type_code (no FK)."
        ),
    )
    template_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc=(
            "Feature template used during training. "
            "References feature_templates.template_id (no FK)."
        ),
    )
    dataset_id: Mapped[str | None] = mapped_column(
        String(20), nullable=True,
        doc=(
            "Dataset used for training this model version. "
            "References datasets.dataset_id (no FK — model versions outlive datasets)."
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
        # Phase 6-B: workspace / company / brand filter indexes
        Index("ix_model_versions_workspace_id", "workspace_id"),
        Index("ix_model_versions_company_brand_type", "company_id", "brand_id", "model_type_code"),
        # NOTE: Partial unique index policy (Phase 6-B update):
        # The original intent was a single-column index:
        #   CREATE UNIQUE INDEX uq_one_production_per_model
        #       ON model_versions (model_name) WHERE status = 'production';
        # With Phase 6-B the production uniqueness scope expands to:
        #   CREATE UNIQUE INDEX uq_production_per_brand
        #       ON model_versions (company_id, brand_id, model_type_code, model_name)
        #       WHERE status = 'production';
        # Neither index can be expressed in SQLAlchemy __table_args__ portably
        # for SQLite. Both are handled via conditional DDL in the Alembic migration.
        # The business rule is enforced in promote_to_production() logic (code level).
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ModelVersionORM {self.model_name!r} {self.version!r} "
            f"status={self.status!r}>"
        )
