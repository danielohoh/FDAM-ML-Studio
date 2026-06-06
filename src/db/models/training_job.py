"""SQLAlchemy ORM model for the ``training_jobs`` table (Phase 4 / Phase 6-B).

Mirrors :class:`~src.jobs.job_registry.TrainingJobRecord`.
The JSON backend is NOT replaced in Phase 4-A; both coexist.

Table design rationale:
- ``job_id``         VARCHAR(20) UNIQUE — business key, format ``tj_YYYYMMDD_NNNN``
- ``dataset_id``     FK → datasets.dataset_id (enforces referential integrity)
- ``selected_models`` JSON              — variable-length list of model keys
- ``metrics_summary`` JSON             — variable-structure summary of best-model metrics
- ``threshold``      NUMERIC(5,4)       — stores values like 0.5000

Verification::

    >>> from src.db.models.training_job import TrainingJobORM
    >>> TrainingJobORM.__tablename__
    'training_jobs'
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class TrainingJobORM(TimestampMixin, Base):
    """ORM model for the ``training_jobs`` table.

    Each row records one training run from request through completion.
    """

    __tablename__ = "training_jobs"

    # ── Primary key ───────────────────────────────────────────────────────
    id: Mapped[int] = mapped_column(pk_bigint, primary_key=True, autoincrement=True)

    # ── Business key ─────────────────────────────────────────────────────
    job_id: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True,
        doc="Business key. Format: tj_YYYYMMDD_NNNN.",
    )

    # ── Foreign key (dataset) ─────────────────────────────────────────────
    dataset_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("datasets.dataset_id", ondelete="RESTRICT"),
        nullable=False,
        doc="ID of the dataset used for training. FK → datasets.dataset_id.",
    )

    # ── Request parameters ────────────────────────────────────────────────
    model_name: Mapped[str] = mapped_column(
        String(200), nullable=False,
        doc="Human-readable name for the resulting model.",
    )
    task: Mapped[str] = mapped_column(
        String(20), nullable=False,
        doc="ML task type: 'classification' | 'regression' | 'anomaly'.",
    )
    target: Mapped[str | None] = mapped_column(
        String(200), nullable=True,
        doc="Target column name. NULL is valid for anomaly detection.",
    )
    selected_models: Mapped[list] = mapped_column(
        JSON, nullable=False, default=list,
        doc='Candidate model keys requested. Example: ["lightgbm", "random_forest"].',
    )
    primary_metric: Mapped[str | None] = mapped_column(
        String(50), nullable=True,
        doc="Metric used to compare candidate models. NULL = use task default.",
    )
    threshold: Mapped[float] = mapped_column(
        Numeric(5, 4), nullable=False, default=0.5,
        doc="Classification decision threshold (0.0000-1.0000).",
    )
    promote: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False,
        doc="Whether to promote the best model to production after training.",
    )

    # ── Status ────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending",
        doc="Job lifecycle status: pending | running | success | failed | canceled.",
    )

    # ── Timing ────────────────────────────────────────────────────────────
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
        doc="Timestamp when the training pipeline began execution.",
    )
    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
        doc="Timestamp when the training pipeline finished (success or failure).",
    )

    # ── Outcome ───────────────────────────────────────────────────────────
    error_message: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        doc="Human-readable error description when status='failed'.",
    )
    result_model_name: Mapped[str | None] = mapped_column(
        String(200), nullable=True,
        doc="model_name of the saved ModelRecord on success.",
    )
    result_version: Mapped[str | None] = mapped_column(
        String(10), nullable=True,
        doc="Version string of the saved ModelRecord on success (e.g. 'v1').",
    )
    metrics_summary: Mapped[dict | None] = mapped_column(
        JSON, nullable=True,
        doc="Summary of best-model metrics: {primary_metric, primary_value, all_metrics, promoted}.",
    )

    # ── Phase 6-B: Workspace / Company / Brand context (all nullable) ─────
    workspace_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc=(
            "Workspace this training job belongs to. "
            "NULL for jobs created before Phase 6-B (treated as 'default')."
        ),
    )
    company_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Company that initiated this training job. No FK — metadata separation.",
    )
    brand_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Brand this training job was created for. No FK — metadata separation.",
    )
    model_type_code: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc=(
            "Business model type this job targets. "
            "References model_types.model_type_code (no FK)."
        ),
    )
    template_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc=(
            "Feature template applied during training. "
            "References feature_templates.template_id (no FK)."
        ),
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_training_jobs_created_at", "created_at"),
        Index("ix_training_jobs_status", "status"),
        Index("ix_training_jobs_model_name", "model_name"),
        Index("ix_training_jobs_dataset_id", "dataset_id"),
        # Phase 6-B: workspace / company / brand filter indexes
        Index("ix_training_jobs_workspace_id", "workspace_id"),
        Index("ix_training_jobs_company_brand", "company_id", "brand_id"),
        Index("ix_training_jobs_model_type_code", "model_type_code"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<TrainingJobORM {self.job_id!r} status={self.status!r}>"
