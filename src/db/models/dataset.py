"""SQLAlchemy ORM model for the ``datasets`` table (Phase 4).

Mirrors :class:`~src.datasets.registry.DatasetRecord` (the JSON-backend dataclass).
The JSON backend is NOT replaced by this model in Phase 4-A; both coexist.

Table design rationale:
- ``dataset_id``     VARCHAR(20) UNIQUE — business key, format ``ds_YYYYMMDD_NNNN``
- ``file_hash``      CHAR(64) UNIQUE    — SHA-256 dedup key (upload idempotency)
- ``schema_json``    JSON               — variable-width column schema dict
- ``missing_summary`` JSON              — variable-width missing-value ratio dict
- Surrogate ``id`` BIGINT PK for FK references and B-tree efficiency

Verification::

    >>> from src.db.models.dataset import DatasetORM
    >>> DatasetORM.__tablename__
    'datasets'
"""
from __future__ import annotations

from sqlalchemy import JSON, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class DatasetORM(TimestampMixin, Base):
    """ORM model for the ``datasets`` table.

    Each row corresponds to one registered CSV dataset.
    """

    __tablename__ = "datasets"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK (internal use only).",
    )

    # ── Business key ─────────────────────────────────────────────────────
    dataset_id: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False, index=True,
        doc="Business key. Format: ds_YYYYMMDD_NNNN.",
    )

    # ── Dataset identity ─────────────────────────────────────────────────
    dataset_name: Mapped[str] = mapped_column(
        String(200), nullable=False,
        doc="Human-readable name assigned at upload time.",
    )
    source_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="csv",
        doc="Source format. Currently always 'csv'.",
    )
    source_path: Mapped[str] = mapped_column(
        Text, nullable=False,
        doc="Relative path to the uploaded CSV file inside DATA_DIR.",
    )
    original_filename: Mapped[str] = mapped_column(
        String(500), nullable=False,
        doc="Original filename as submitted by the uploader.",
    )

    # ── Deduplication key ─────────────────────────────────────────────────
    file_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False,
        doc="SHA-256 hex digest of the file content (64 characters). Dedup key.",
    )

    # ── Statistics ────────────────────────────────────────────────────────
    row_count: Mapped[int] = mapped_column(
        Integer, nullable=False,
        doc="Number of data rows in the CSV (excluding header).",
    )
    column_count: Mapped[int] = mapped_column(
        Integer, nullable=False,
        doc="Number of columns in the CSV.",
    )

    # ── Variable-structure fields (JSONB on PG, JSON on SQLite) ──────────
    schema_json: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict,
        doc='Column schema: {"column_name": "dtype_string", ...}.',
    )
    missing_summary: Mapped[dict] = mapped_column(
        JSON, nullable=False, default=dict,
        doc='Missing value ratios: {"column_name": 0.05, ...}.',
    )

    # ── Audit ─────────────────────────────────────────────────────────────
    created_by: Mapped[str] = mapped_column(
        String(100), nullable=False, default="local_user",
        doc="Identifier of the user or process that registered the dataset.",
    )

    # ── Supplementary indexes ─────────────────────────────────────────────
    __table_args__ = (
        Index("ix_datasets_created_at", "created_at"),
        Index("ix_datasets_dataset_name", "dataset_name"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<DatasetORM {self.dataset_id!r} name={self.dataset_name!r}>"
