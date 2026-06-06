"""SQLAlchemy ORM model for the ``prediction_logs`` table (Phase 4 / Phase 6-B).

Mirrors :class:`~src.serving.prediction_logger.PredictionLogEntry`.
The JSON backend (JSONL append) is NOT replaced in Phase 4-A; both coexist.

Table design rationale:
- ``request_id``  VARCHAR(40) UNIQUE — business key (req_YYYYMMDD_HHMMSS_NNNNNN)
- No FK to model_versions — logs must survive model archival/deletion
- ``prediction``  NUMERIC(15,8) — unifies int labels and float regression values
- ``input_hash``  CHAR(16)       — SHA-256[:16] of serialised input (no PII stored)
- ``predicted_at`` TIMESTAMPTZ  — indexed DESC for time-range queries
- Partitioning by ``predicted_at`` is a future option when log volume exceeds ~10M rows

Verification::

    >>> from src.db.models.prediction_log import PredictionLogORM
    >>> PredictionLogORM.__tablename__
    'prediction_logs'
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Index, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, pk_bigint


class PredictionLogORM(Base):
    """ORM model for the ``prediction_logs`` table.

    Each row records one inference call (single-record or one row of a batch).
    The table is append-only in practice; rows are never updated after insert.

    Note: Does NOT inherit :class:`TimestampMixin` because ``predicted_at``
    carries the creation timestamp semantics with a more descriptive name.
    """

    __tablename__ = "prediction_logs"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(pk_bigint, primary_key=True, autoincrement=True)

    # ── Business key ─────────────────────────────────────────────────────
    request_id: Mapped[str] = mapped_column(
        String(40), unique=True, nullable=False,
        doc="Globally unique request ID. Format: req_YYYYMMDD_HHMMSS_NNNNNN.",
    )

    # ── Model reference (no FK — logs outlive model versions) ────────────
    model_name: Mapped[str] = mapped_column(
        String(200), nullable=False,
        doc="Model name at inference time.",
    )
    version: Mapped[str] = mapped_column(
        String(10), nullable=False,
        doc="Model version string at inference time (e.g. 'v1').",
    )

    # ── Input fingerprint (original input is NOT stored) ─────────────────
    input_hash: Mapped[str] = mapped_column(
        String(16), nullable=False,
        doc="SHA-256[:16] hex digest of the serialised input. PII-free traceability.",
    )

    # ── Prediction result ─────────────────────────────────────────────────
    prediction: Mapped[float] = mapped_column(
        Numeric(15, 8), nullable=False,
        doc="Raw model output. Int labels (0/1/-1) and float regression values both fit.",
    )
    probability: Mapped[float | None] = mapped_column(
        Numeric(8, 6), nullable=True,
        doc="Positive-class probability for classification models (NULL otherwise).",
    )
    score: Mapped[float | None] = mapped_column(
        Numeric(15, 8), nullable=True,
        doc="Anomaly score for anomaly-detection models (NULL otherwise).",
    )

    # ── Metadata ──────────────────────────────────────────────────────────
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Timestamp of inference (set by DB server at insert time).",
    )
    caller: Mapped[str] = mapped_column(
        String(100), nullable=False, default="api",
        doc="Identifier of the caller: 'api' | 'cli' | 'local' | custom.",
    )
    latency_ms: Mapped[float] = mapped_column(
        Numeric(10, 3), nullable=False, default=0.0,
        doc="End-to-end inference latency in milliseconds.",
    )

    # ── Phase 6-B: Workspace / Company / Brand context (all nullable) ─────
    workspace_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc=(
            "Workspace this prediction was made in. "
            "NULL for predictions made before Phase 6-B (treated as 'default')."
        ),
    )
    company_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Company context at inference time. No FK — logs outlive companies.",
    )
    brand_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Brand context at inference time. No FK — logs outlive brands.",
    )
    model_type_code: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc="Business model type at inference time. No FK — logs are append-only.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_prediction_logs_predicted_at", "predicted_at"),
        Index("ix_prediction_logs_model_name", "model_name"),
        Index("ix_prediction_logs_model_version", "model_name", "version"),
        Index("ix_prediction_logs_caller", "caller"),
        # Phase 6-B: workspace / company / brand filter indexes
        Index("ix_prediction_logs_workspace_id", "workspace_id"),
        Index("ix_prediction_logs_company_brand", "company_id", "brand_id"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<PredictionLogORM {self.request_id!r} "
            f"model={self.model_name!r} prediction={self.prediction}>"
        )
