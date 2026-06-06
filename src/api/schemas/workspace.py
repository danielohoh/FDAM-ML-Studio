"""Pydantic schemas for the Workspace API (Phase 6-C)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    """Request body for POST /workspaces."""

    workspace_id: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Unique workspace identifier. Example: 'default', 'company_a_workspace'.",
    )
    workspace_name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Display name. Example: '기본 워크스페이스'.",
    )
    description: str | None = Field(
        None,
        description="Optional description of the workspace purpose.",
    )


class WorkspaceUpdate(BaseModel):
    """Request body for PUT /workspaces/{workspace_id}."""

    workspace_name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None


class WorkspaceResponse(BaseModel):
    """Response payload for Workspace endpoints."""

    workspace_id: str
    workspace_name: str
    description: str | None
    created_at: str


__all__ = ["WorkspaceCreate", "WorkspaceResponse", "WorkspaceUpdate"]
