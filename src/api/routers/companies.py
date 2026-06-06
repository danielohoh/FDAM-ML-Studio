"""FastAPI router for the Company and Brand APIs (Phase 6-C).

Company endpoints (under ``/companies``):

- ``GET  /companies``                           — list all companies
- ``POST /companies``                           — create a company
- ``GET  /companies/{company_id}``              — get one company
- ``PUT  /companies/{company_id}``              — update a company

Brand endpoints nested under companies:

- ``GET  /companies/{company_id}/brands``       — list brands for a company
- ``POST /companies/{company_id}/brands``       — create a brand for a company

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true``.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.brand import BrandCreate, BrandResponse
from src.api.schemas.common import ApiResponse
from src.api.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from src.repositories.brand_repo import get_brand_repository
from src.repositories.company_repo import get_company_repository

router = APIRouter(
    prefix="/companies",
    tags=["Companies"],
    dependencies=[Depends(verify_api_key)],
)


def _company_or_404(company_id: str) -> dict:
    repo = get_company_repository()
    record = repo.get_by_id(company_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{company_id}' not found.",
        )
    return record


# ─── GET /companies ───────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[CompanyResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all companies",
)
async def list_companies(
    workspace_id: str | None = None,
) -> ApiResponse[list[CompanyResponse]]:
    repo = get_company_repository()
    return ApiResponse[list[CompanyResponse]](
        success=True,
        message="OK",
        data=[CompanyResponse(**c) for c in repo.list_all(workspace_id=workspace_id)],
    )


# ─── POST /companies ──────────────────────────────────────────────────────────


@router.post(
    "",
    response_model=ApiResponse[CompanyResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a company",
    description="Creates a new company. ``company_id`` must be unique.",
)
async def create_company(req: CompanyCreate) -> ApiResponse[CompanyResponse]:
    repo = get_company_repository()
    try:
        record = repo.create(
            company_id=req.company_id,
            company_name=req.company_name,
            workspace_id=req.workspace_id,
            business_type=req.business_type,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApiResponse[CompanyResponse](
        success=True,
        message=f"Company '{req.company_id}' created.",
        data=CompanyResponse(**record),
    )


# ─── GET /companies/{company_id} ─────────────────────────────────────────────


@router.get(
    "/{company_id}",
    response_model=ApiResponse[CompanyResponse],
    status_code=status.HTTP_200_OK,
    summary="Get one company",
)
async def get_company(company_id: str) -> ApiResponse[CompanyResponse]:
    record = _company_or_404(company_id)
    return ApiResponse[CompanyResponse](
        success=True,
        message="OK",
        data=CompanyResponse(**record),
    )


# ─── PUT /companies/{company_id} ─────────────────────────────────────────────


@router.put(
    "/{company_id}",
    response_model=ApiResponse[CompanyResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a company",
)
async def update_company(
    company_id: str,
    req: CompanyUpdate,
) -> ApiResponse[CompanyResponse]:
    repo = get_company_repository()
    record = repo.update(
        company_id,
        company_name=req.company_name,
        workspace_id=req.workspace_id,
        business_type=req.business_type,
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Company '{company_id}' not found.",
        )
    return ApiResponse[CompanyResponse](
        success=True,
        message=f"Company '{company_id}' updated.",
        data=CompanyResponse(**record),
    )


# ─── GET /companies/{company_id}/brands ──────────────────────────────────────


@router.get(
    "/{company_id}/brands",
    response_model=ApiResponse[list[BrandResponse]],
    status_code=status.HTTP_200_OK,
    summary="List brands for a company",
    description="Returns all brands scoped to ``company_id``, oldest first.",
)
async def list_brands_by_company(
    company_id: str,
) -> ApiResponse[list[BrandResponse]]:
    _company_or_404(company_id)  # 404 if company doesn't exist
    brand_repo = get_brand_repository()
    return ApiResponse[list[BrandResponse]](
        success=True,
        message="OK",
        data=[BrandResponse(**b) for b in brand_repo.list_by_company(company_id)],
    )


# ─── POST /companies/{company_id}/brands ─────────────────────────────────────


@router.post(
    "/{company_id}/brands",
    response_model=ApiResponse[BrandResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a brand under a company",
    description="``brand_id`` must be unique across all companies.",
)
async def create_brand_for_company(
    company_id: str,
    req: BrandCreate,
) -> ApiResponse[BrandResponse]:
    company = _company_or_404(company_id)  # 404 if company doesn't exist
    brand_repo = get_brand_repository()
    try:
        record = brand_repo.create(
            brand_id=req.brand_id,
            company_id=company_id,
            brand_name=req.brand_name,
            industry_type=req.industry_type,
            workspace_id=req.workspace_id or company.get("workspace_id"),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApiResponse[BrandResponse](
        success=True,
        message=f"Brand '{req.brand_id}' created.",
        data=BrandResponse(**record),
    )


__all__ = ["router"]
