"""FastAPI router for the ModelType API (Phase 6-C).

Exposes four endpoints under ``/model-types``:

- ``GET  /model-types``                    — list all model types
- ``POST /model-types``                    — create a model type
- ``GET  /model-types/{model_type_code}``  — get one model type
- ``PUT  /model-types/{model_type_code}``  — update name/description

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true``.

Seed model types (inserted by Phase 6-B Alembic migration):
  sales_drop_prediction, procurement_risk, qscv_risk,
  sales_forecast, closure_risk
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.model_type import ModelTypeCreate, ModelTypeResponse, ModelTypeUpdate
from src.repositories.model_type_repo import get_model_type_repository

router = APIRouter(
    prefix="/model-types",
    tags=["Model Types"],
    dependencies=[Depends(verify_api_key)],
)


def _get_or_404(model_type_code: str) -> dict:
    repo = get_model_type_repository()
    record = repo.get_by_code(model_type_code)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ModelType '{model_type_code}' not found.",
        )
    return record


# ─── GET /model-types ─────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[ModelTypeResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all model types",
    description="Returns all model types sorted by code (alphabetical).",
)
async def list_model_types() -> ApiResponse[list[ModelTypeResponse]]:
    repo = get_model_type_repository()
    return ApiResponse[list[ModelTypeResponse]](
        success=True,
        message="OK",
        data=[ModelTypeResponse(**m) for m in repo.list_all()],
    )


# ─── POST /model-types ────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=ApiResponse[ModelTypeResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a model type",
    description=(
        "Creates a new model-type master record. "
        "``model_type_code`` must be snake_case and unique."
    ),
)
async def create_model_type(req: ModelTypeCreate) -> ApiResponse[ModelTypeResponse]:
    repo = get_model_type_repository()
    try:
        record = repo.create(
            model_type_code=req.model_type_code,
            model_type_name=req.model_type_name,
            description=req.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApiResponse[ModelTypeResponse](
        success=True,
        message=f"ModelType '{req.model_type_code}' created.",
        data=ModelTypeResponse(**record),
    )


# ─── GET /model-types/{model_type_code} ──────────────────────────────────────


@router.get(
    "/{model_type_code}",
    response_model=ApiResponse[ModelTypeResponse],
    status_code=status.HTTP_200_OK,
    summary="Get one model type",
)
async def get_model_type(model_type_code: str) -> ApiResponse[ModelTypeResponse]:
    record = _get_or_404(model_type_code)
    return ApiResponse[ModelTypeResponse](
        success=True,
        message="OK",
        data=ModelTypeResponse(**record),
    )


# ─── PUT /model-types/{model_type_code} ──────────────────────────────────────


@router.put(
    "/{model_type_code}",
    response_model=ApiResponse[ModelTypeResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a model type",
    description="Update ``model_type_name`` and/or ``description``.",
)
async def update_model_type(
    model_type_code: str,
    req: ModelTypeUpdate,
) -> ApiResponse[ModelTypeResponse]:
    repo = get_model_type_repository()
    record = repo.update(
        model_type_code,
        model_type_name=req.model_type_name,
        description=req.description,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ModelType '{model_type_code}' not found.",
        )
    return ApiResponse[ModelTypeResponse](
        success=True,
        message=f"ModelType '{model_type_code}' updated.",
        data=ModelTypeResponse(**record),
    )


__all__ = ["router"]
