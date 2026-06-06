"""Pydantic schemas for the Brand API (Phase 6-C)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class BrandCreate(BaseModel):
    """Request body for POST /companies/{company_id}/brands."""

    brand_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique brand identifier. Example: 'demo_brand', 'B001'.",
    )
    brand_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Display name. Example: '데모 브랜드', 'A치킨'.",
    )
    industry_type: str | None = Field(
        None,
        max_length=100,
        description="Industry category. Example: 'chicken', 'coffee', 'meat'.",
    )
    workspace_id: str | None = Field(
        None,
        max_length=64,
        description="Owning workspace. Inherited from company if omitted.",
    )


class BrandUpdate(BaseModel):
    """Request body for PUT /brands/{brand_id}."""

    brand_name: str | None = Field(None, min_length=1, max_length=255)
    industry_type: str | None = None
    workspace_id: str | None = Field(None, max_length=64)


class BrandResponse(BaseModel):
    """Response payload for Brand endpoints."""

    brand_id: str
    company_id: str | None
    workspace_id: str | None
    brand_name: str
    industry_type: str | None
    created_at: str


__all__ = ["BrandCreate", "BrandResponse", "BrandUpdate"]
