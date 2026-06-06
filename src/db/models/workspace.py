"""SQLAlchemy ORM model for the ``workspaces`` table (Phase 6-B).

A Workspace is the top-level container that groups all ML resources
(datasets, training jobs, models, predictions) for a given customer project
or demo environment.

The ``default`` workspace is pre-seeded by the Phase 6-B Alembic migration
so that all resources created before Phase 6 continue to operate
without modification.

Verification::

    >>> from src.db.models.workspace import WorkspaceORM
    >>> WorkspaceORM.__tablename__
    'workspaces'
"""
from __future__ import annotations

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class WorkspaceORM(TimestampMixin, Base):
    """ORM model for the ``workspaces`` table.

    Each row represents one isolated work environment. Resources
    (datasets, training jobs, model versions, prediction logs) reference
    their workspace via a nullable ``workspace_id`` VARCHAR column.
    """

    __tablename__ = "workspaces"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Business key ─────────────────────────────────────────────────────
    workspace_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True,
        doc="Human-readable workspace identifier. Example: 'default', 'company_a'.",
    )

    # ── Display fields ────────────────────────────────────────────────────
    workspace_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Display name for the workspace. Example: '기본 워크스페이스'.",
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        doc="Optional description of the workspace purpose.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_workspaces_workspace_name", "workspace_name"),
        Index("ix_workspaces_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<WorkspaceORM {self.workspace_id!r} name={self.workspace_name!r}>"
