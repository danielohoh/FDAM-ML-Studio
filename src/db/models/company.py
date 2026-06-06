"""SQLAlchemy ORM model for the ``companies`` table (Phase 6-B).

A Company represents a franchise headquarters (본사) that owns one or more
brands. It is scoped to a Workspace.

No FK constraint to ``workspaces`` is applied — follows the same metadata
separation policy as other FDAM ML Studio tables (cf. prediction_logs).

Verification::

    >>> from src.db.models.company import CompanyORM
    >>> CompanyORM.__tablename__
    'companies'
"""
from __future__ import annotations

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from src.db.base import Base, TimestampMixin, pk_bigint


class CompanyORM(TimestampMixin, Base):
    """ORM model for the ``companies`` table.

    Each row represents one franchise headquarters within a workspace.
    """

    __tablename__ = "companies"

    # ── Primary key (surrogate) ───────────────────────────────────────────
    id: Mapped[int] = mapped_column(
        pk_bigint, primary_key=True, autoincrement=True,
        doc="Auto-increment surrogate PK.",
    )

    # ── Business key ─────────────────────────────────────────────────────
    company_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True,
        doc="Human-readable company identifier. Example: 'demo_company', 'C001'.",
    )

    # ── Workspace context (no FK — metadata separation policy) ────────────
    workspace_id: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
        doc="Owning workspace identifier. References workspaces.workspace_id (no FK).",
    )

    # ── Company identity ──────────────────────────────────────────────────
    company_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
        doc="Display name for the company. Example: '데모 고객사', 'A치킨 본사'.",
    )
    business_type: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        doc="Industry / business type. Example: '외식 프랜차이즈', '커피 전문점'.",
    )

    # ── Indexes ───────────────────────────────────────────────────────────
    __table_args__ = (
        Index("ix_companies_workspace_id", "workspace_id"),
        Index("ix_companies_company_name", "company_name"),
        Index("ix_companies_created_at", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<CompanyORM {self.company_id!r} name={self.company_name!r}>"
