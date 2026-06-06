"""Pydantic schemas for the Company API (Phase 6-C)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class CompanyCreate(BaseModel):
    """Request body for POST /companies."""

    company_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique company identifier. Example: 'demo_company', 'C001'.",
    )
    company_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Display name. Example: '데모 고객사', 'A치킨 본사'.",
    )
    workspace_id: str | None = Field(
        None,
        max_length=64,
        description="Owning workspace. Defaults to 'default' if omitted.",
    )
    business_type: str | None = Field(
        None,
        max_length=100,
        description="Industry / business type. Example: '외식 프랜차이즈'.",
    )


class CompanyUpdate(BaseModel):
    """Request body for PUT /companies/{company_id}."""

    company_name: str | None = Field(None, min_length=1, max_length=255)
    workspace_id: str | None = Field(None, max_length=64)
    business_type: str | None = None


class CompanyResponse(BaseModel):
    """Response payload for Company endpoints."""

    company_id: str
    company_name: str
    workspace_id: str | None
    business_type: str | None
    created_at: str


__all__ = ["CompanyCreate", "CompanyResponse", "CompanyUpdate"]
