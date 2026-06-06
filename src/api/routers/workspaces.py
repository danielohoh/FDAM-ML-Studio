"""FastAPI router for the Workspace API (Phase 6-C).

Exposes five endpoints under ``/workspaces``:

- ``GET    /workspaces``                  — list all workspaces
- ``POST   /workspaces``                  — create a workspace
- ``GET    /workspaces/{workspace_id}``   — get one workspace
- ``PUT    /workspaces/{workspace_id}``   — update workspace name/description
- ``DELETE /workspaces/{workspace_id}``   — delete a workspace

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true``.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.workspace import WorkspaceCreate, WorkspaceResponse, WorkspaceUpdate
from src.repositories.workspace_repo import get_workspace_repository

router = APIRouter(
    prefix="/workspaces",
    tags=["Workspaces"],
    dependencies=[Depends(verify_api_key)],
)


def _get_or_404(workspace_id: str) -> dict:
    repo = get_workspace_repository()
    record = repo.get_by_id(workspace_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found.",
        )
    return record


# ─── GET /workspaces ──────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[WorkspaceResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all workspaces",
    description="Returns all registered workspaces, oldest first.",
)
async def list_workspaces() -> ApiResponse[list[WorkspaceResponse]]:
    repo = get_workspace_repository()
    return ApiResponse[list[WorkspaceResponse]](
        success=True,
        message="OK",
        data=[WorkspaceResponse(**w) for w in repo.list_all()],
    )


# ─── POST /workspaces ─────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=ApiResponse[WorkspaceResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a workspace",
    description="Creates a new workspace. ``workspace_id`` must be unique.",
)
async def create_workspace(
    req: WorkspaceCreate,
) -> ApiResponse[WorkspaceResponse]:
    repo = get_workspace_repository()
    try:
        record = repo.create(
            workspace_id=req.workspace_id,
            workspace_name=req.workspace_name,
            description=req.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApiResponse[WorkspaceResponse](
        success=True,
        message=f"Workspace '{req.workspace_id}' created.",
        data=WorkspaceResponse(**record),
    )


# ─── GET /workspaces/{workspace_id} ──────────────────────────────────────────


@router.get(
    "/{workspace_id}",
    response_model=ApiResponse[WorkspaceResponse],
    status_code=status.HTTP_200_OK,
    summary="Get one workspace",
)
async def get_workspace(workspace_id: str) -> ApiResponse[WorkspaceResponse]:
    record = _get_or_404(workspace_id)
    return ApiResponse[WorkspaceResponse](
        success=True,
        message="OK",
        data=WorkspaceResponse(**record),
    )


# ─── PUT /workspaces/{workspace_id} ──────────────────────────────────────────


@router.put(
    "/{workspace_id}",
    response_model=ApiResponse[WorkspaceResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a workspace",
    description="Update ``workspace_name`` and/or ``description``.",
)
async def update_workspace(
    workspace_id: str,
    req: WorkspaceUpdate,
) -> ApiResponse[WorkspaceResponse]:
    repo = get_workspace_repository()
    record = repo.update(
        workspace_id,
        workspace_name=req.workspace_name,
        description=req.description,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found.",
        )
    return ApiResponse[WorkspaceResponse](
        success=True,
        message=f"Workspace '{workspace_id}' updated.",
        data=WorkspaceResponse(**record),
    )


# ─── DELETE /workspaces/{workspace_id} ───────────────────────────────────────


@router.delete(
    "/{workspace_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete a workspace",
    description="Permanently deletes a workspace record.",
)
async def delete_workspace(workspace_id: str) -> ApiResponse[None]:
    repo = get_workspace_repository()
    deleted = repo.delete(workspace_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workspace '{workspace_id}' not found.",
        )
    return ApiResponse[None](
        success=True,
        message=f"Workspace '{workspace_id}' deleted.",
        data=None,
    )


__all__ = ["router"]
