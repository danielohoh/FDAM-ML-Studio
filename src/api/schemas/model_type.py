"""Pydantic schemas for the ModelType API (Phase 6-C)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class ModelTypeCreate(BaseModel):
    """Request body for POST /model-types."""

    model_type_code: str = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z][a-z0-9_]*$",
        description=(
            "Stable snake_case code. "
            "Example: 'sales_drop_prediction', 'procurement_risk'."
        ),
    )
    model_type_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Korean display name. Example: '매출 하락 예측'.",
    )
    description: str | None = Field(
        None,
        description="Optional description of what this model type predicts.",
    )


class ModelTypeUpdate(BaseModel):
    """Request body for PUT /model-types/{model_type_code}."""

    model_type_name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None


class ModelTypeResponse(BaseModel):
    """Response payload for ModelType endpoints."""

    model_type_code: str
    model_type_name: str
    description: str | None
    created_at: str


__all__ = ["ModelTypeCreate", "ModelTypeResponse", "ModelTypeUpdate"]
