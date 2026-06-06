"""FastAPI router for the standalone Brand endpoints (Phase 6-C).

Exposes endpoints under ``/brands`` for individual brand lookup and update.
Brand creation is done through ``POST /companies/{company_id}/brands``
(see :mod:`src.api.routers.companies`).

- ``GET /brands/{brand_id}``  — get one brand
- ``PUT /brands/{brand_id}``  — update a brand

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true``.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.brand import BrandResponse, BrandUpdate
from src.api.schemas.common import ApiResponse
from src.repositories.brand_repo import get_brand_repository

router = APIRouter(
    prefix="/brands",
    tags=["Brands"],
    dependencies=[Depends(verify_api_key)],
)


# ─── GET /brands/{brand_id} ───────────────────────────────────────────────────


@router.get(
    "/{brand_id}",
    response_model=ApiResponse[BrandResponse],
    status_code=status.HTTP_200_OK,
    summary="Get one brand by brand_id",
)
async def get_brand(brand_id: str) -> ApiResponse[BrandResponse]:
    repo = get_brand_repository()
    record = repo.get_by_id(brand_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brand '{brand_id}' not found.",
        )
    return ApiResponse[BrandResponse](
        success=True,
        message="OK",
        data=BrandResponse(**record),
    )


# ─── PUT /brands/{brand_id} ───────────────────────────────────────────────────


@router.put(
    "/{brand_id}",
    response_model=ApiResponse[BrandResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a brand",
    description="Update ``brand_name``, ``industry_type``, or ``workspace_id``.",
)
async def update_brand(
    brand_id: str,
    req: BrandUpdate,
) -> ApiResponse[BrandResponse]:
    repo = get_brand_repository()
    record = repo.update(
        brand_id,
        brand_name=req.brand_name,
        industry_type=req.industry_type,
        workspace_id=req.workspace_id,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Brand '{brand_id}' not found.",
        )
    return ApiResponse[BrandResponse](
        success=True,
        message=f"Brand '{brand_id}' updated.",
        data=BrandResponse(**record),
    )


__all__ = ["router"]
