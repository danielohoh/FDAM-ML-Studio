"""FastAPI router for the Feature Template API (Phase 6-D).

Exposes 14 endpoints under ``/feature-templates``:

Feature Template CRUD:
  GET    /feature-templates
  POST   /feature-templates
  GET    /feature-templates/{template_id}
  PUT    /feature-templates/{template_id}
  DELETE /feature-templates/{template_id}

Feature Items (per template):
  GET    /feature-templates/{template_id}/items
  POST   /feature-templates/{template_id}/items
  PUT    /feature-templates/{template_id}/items/{item_id}
  DELETE /feature-templates/{template_id}/items/{item_id}

Column Mappings (per template):
  GET    /feature-templates/{template_id}/mappings
  POST   /feature-templates/{template_id}/mappings
  PUT    /feature-templates/{template_id}/mappings/{mapping_id}
  DELETE /feature-templates/{template_id}/mappings/{mapping_id}
  POST   /feature-templates/{template_id}/auto-map

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true``.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.feature_template import (
    AutoMapRequest,
    AutoMapResponse,
    AutoMapResult,
    FeatureColumnMappingCreate,
    FeatureColumnMappingResponse,
    FeatureColumnMappingUpdate,
    FeatureTemplateCreate,
    FeatureTemplateItemCreate,
    FeatureTemplateItemResponse,
    FeatureTemplateItemUpdate,
    FeatureTemplateResponse,
    FeatureTemplateUpdate,
)
from src.repositories.feature_template_repo import get_feature_template_repository

router = APIRouter(
    prefix="/feature-templates",
    tags=["Feature Templates"],
    dependencies=[Depends(verify_api_key)],
)


def _template_or_404(template_id: str) -> dict:
    repo = get_feature_template_repository()
    record = repo.get_template(template_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FeatureTemplate '{template_id}' not found.",
        )
    return record


# ─── GET /feature-templates ───────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[FeatureTemplateResponse]],
    status_code=status.HTTP_200_OK,
    summary="List feature templates",
    description=(
        "Returns all feature templates, oldest first. "
        "Optionally filter by ``model_type_code``, ``scope_type``, "
        "``company_id``, or ``brand_id``."
    ),
)
async def list_feature_templates(
    model_type_code: str | None = Query(None),
    scope_type: str | None = Query(None),
    company_id: str | None = Query(None),
    brand_id: str | None = Query(None),
) -> ApiResponse[list[FeatureTemplateResponse]]:
    repo = get_feature_template_repository()
    records = repo.list_templates(
        model_type_code=model_type_code,
        scope_type=scope_type,
        company_id=company_id,
        brand_id=brand_id,
    )
    return ApiResponse[list[FeatureTemplateResponse]](
        success=True,
        message="OK",
        data=[FeatureTemplateResponse(**r) for r in records],
    )


# ─── POST /feature-templates ──────────────────────────────────────────────────


@router.post(
    "",
    response_model=ApiResponse[FeatureTemplateResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a feature template",
    description="``template_id`` must be unique.",
)
async def create_feature_template(
    req: FeatureTemplateCreate,
) -> ApiResponse[FeatureTemplateResponse]:
    repo = get_feature_template_repository()
    try:
        record = repo.create_template(
            template_id=req.template_id,
            template_name=req.template_name,
            task=req.task,
            model_type_code=req.model_type_code,
            target_column=req.target_column,
            scope_type=req.scope_type,
            workspace_id=req.workspace_id,
            company_id=req.company_id,
            brand_id=req.brand_id,
            description=req.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return ApiResponse[FeatureTemplateResponse](
        success=True,
        message=f"FeatureTemplate '{req.template_id}' created.",
        data=FeatureTemplateResponse(**record),
    )


# ─── GET /feature-templates/{template_id} ────────────────────────────────────


@router.get(
    "/{template_id}",
    response_model=ApiResponse[FeatureTemplateResponse],
    status_code=status.HTTP_200_OK,
    summary="Get one feature template",
)
async def get_feature_template(
    template_id: str,
) -> ApiResponse[FeatureTemplateResponse]:
    record = _template_or_404(template_id)
    return ApiResponse[FeatureTemplateResponse](
        success=True,
        message="OK",
        data=FeatureTemplateResponse(**record),
    )


# ─── PUT /feature-templates/{template_id} ────────────────────────────────────


@router.put(
    "/{template_id}",
    response_model=ApiResponse[FeatureTemplateResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a feature template",
)
async def update_feature_template(
    template_id: str,
    req: FeatureTemplateUpdate,
) -> ApiResponse[FeatureTemplateResponse]:
    repo = get_feature_template_repository()
    record = repo.update_template(
        template_id,
        **req.model_dump(exclude_unset=True),
    )
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FeatureTemplate '{template_id}' not found.",
        )
    return ApiResponse[FeatureTemplateResponse](
        success=True,
        message=f"FeatureTemplate '{template_id}' updated.",
        data=FeatureTemplateResponse(**record),
    )


# ─── DELETE /feature-templates/{template_id} ─────────────────────────────────


@router.delete(
    "/{template_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete a feature template",
    description=(
        "Permanently deletes the template and **all** its items and column mappings."
    ),
)
async def delete_feature_template(
    template_id: str,
) -> ApiResponse[None]:
    repo = get_feature_template_repository()
    deleted = repo.delete_template(template_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"FeatureTemplate '{template_id}' not found.",
        )
    return ApiResponse[None](
        success=True,
        message=f"FeatureTemplate '{template_id}' deleted.",
        data=None,
    )


# ─── GET /feature-templates/{template_id}/items ───────────────────────────────


@router.get(
    "/{template_id}/items",
    response_model=ApiResponse[list[FeatureTemplateItemResponse]],
    status_code=status.HTTP_200_OK,
    summary="List feature items for a template",
    description="Returns items ordered by ``sort_order`` then ``id``.",
)
async def list_items(
    template_id: str,
) -> ApiResponse[list[FeatureTemplateItemResponse]]:
    _template_or_404(template_id)  # 404 guard
    repo = get_feature_template_repository()
    return ApiResponse[list[FeatureTemplateItemResponse]](
        success=True,
        message="OK",
        data=[FeatureTemplateItemResponse(**i) for i in repo.list_items(template_id)],
    )


# ─── POST /feature-templates/{template_id}/items ──────────────────────────────


@router.post(
    "/{template_id}/items",
    response_model=ApiResponse[FeatureTemplateItemResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Add a feature item to a template",
)
async def add_item(
    template_id: str,
    req: FeatureTemplateItemCreate,
) -> ApiResponse[FeatureTemplateItemResponse]:
    repo = get_feature_template_repository()
    try:
        record = repo.add_item(
            template_id=template_id,
            feature_name=req.feature_name,
            feature_group=req.feature_group,
            feature_type=req.feature_type,
            required_yn=req.required_yn,
            default_value=req.default_value,
            description=req.description,
            sort_order=req.sort_order,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ApiResponse[FeatureTemplateItemResponse](
        success=True,
        message=f"Item '{req.feature_name}' added to template '{template_id}'.",
        data=FeatureTemplateItemResponse(**record),
    )


# ─── PUT /feature-templates/{template_id}/items/{item_id} ────────────────────


@router.put(
    "/{template_id}/items/{item_id}",
    response_model=ApiResponse[FeatureTemplateItemResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a feature item",
)
async def update_item(
    template_id: str,
    item_id: int,
    req: FeatureTemplateItemUpdate,
) -> ApiResponse[FeatureTemplateItemResponse]:
    _template_or_404(template_id)  # 404 guard
    repo = get_feature_template_repository()
    record = repo.update_item(item_id, **req.model_dump(exclude_unset=True))
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature item {item_id} not found.",
        )
    return ApiResponse[FeatureTemplateItemResponse](
        success=True,
        message=f"Item {item_id} updated.",
        data=FeatureTemplateItemResponse(**record),
    )


# ─── DELETE /feature-templates/{template_id}/items/{item_id} ─────────────────


@router.delete(
    "/{template_id}/items/{item_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete a feature item",
)
async def delete_item(
    template_id: str,
    item_id: int,
) -> ApiResponse[None]:
    _template_or_404(template_id)  # 404 guard
    repo = get_feature_template_repository()
    deleted = repo.delete_item(item_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature item {item_id} not found.",
        )
    return ApiResponse[None](
        success=True,
        message=f"Item {item_id} deleted.",
        data=None,
    )


# ─── GET /feature-templates/{template_id}/mappings ───────────────────────────


@router.get(
    "/{template_id}/mappings",
    response_model=ApiResponse[list[FeatureColumnMappingResponse]],
    status_code=status.HTTP_200_OK,
    summary="List column mappings for a template",
    description="Optionally filter by ``dataset_id``.",
)
async def list_mappings(
    template_id: str,
    dataset_id: str | None = Query(None),
) -> ApiResponse[list[FeatureColumnMappingResponse]]:
    _template_or_404(template_id)
    repo = get_feature_template_repository()
    records = repo.list_mappings(template_id, dataset_id=dataset_id)
    return ApiResponse[list[FeatureColumnMappingResponse]](
        success=True,
        message="OK",
        data=[FeatureColumnMappingResponse(**m) for m in records],
    )


# ─── POST /feature-templates/{template_id}/mappings ──────────────────────────


@router.post(
    "/{template_id}/mappings",
    response_model=ApiResponse[FeatureColumnMappingResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a column mapping",
    description=(
        "Maps a source CSV column name to the standard feature name "
        "defined in this template."
    ),
)
async def create_mapping(
    template_id: str,
    req: FeatureColumnMappingCreate,
) -> ApiResponse[FeatureColumnMappingResponse]:
    repo = get_feature_template_repository()
    try:
        record = repo.create_mapping(
            template_id=template_id,
            standard_feature_name=req.standard_feature_name,
            source_column_name=req.source_column_name,
            dataset_id=req.dataset_id,
            transform_rule=req.transform_rule,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ApiResponse[FeatureColumnMappingResponse](
        success=True,
        message="Column mapping created.",
        data=FeatureColumnMappingResponse(**record),
    )


# ─── PUT /feature-templates/{template_id}/mappings/{mapping_id} ──────────────


@router.put(
    "/{template_id}/mappings/{mapping_id}",
    response_model=ApiResponse[FeatureColumnMappingResponse],
    status_code=status.HTTP_200_OK,
    summary="Update a column mapping",
)
async def update_mapping(
    template_id: str,
    mapping_id: int,
    req: FeatureColumnMappingUpdate,
) -> ApiResponse[FeatureColumnMappingResponse]:
    _template_or_404(template_id)
    repo = get_feature_template_repository()
    record = repo.update_mapping(mapping_id, **req.model_dump(exclude_unset=True))
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping {mapping_id} not found.",
        )
    return ApiResponse[FeatureColumnMappingResponse](
        success=True,
        message=f"Mapping {mapping_id} updated.",
        data=FeatureColumnMappingResponse(**record),
    )


# ─── DELETE /feature-templates/{template_id}/mappings/{mapping_id} ───────────


@router.delete(
    "/{template_id}/mappings/{mapping_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Delete a column mapping",
)
async def delete_mapping(
    template_id: str,
    mapping_id: int,
) -> ApiResponse[None]:
    _template_or_404(template_id)
    repo = get_feature_template_repository()
    deleted = repo.delete_mapping(mapping_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mapping {mapping_id} not found.",
        )
    return ApiResponse[None](
        success=True,
        message=f"Mapping {mapping_id} deleted.",
        data=None,
    )


# ─── POST /feature-templates/{template_id}/auto-map ──────────────────────────


@router.post(
    "/{template_id}/auto-map",
    response_model=ApiResponse[AutoMapResponse],
    status_code=status.HTTP_200_OK,
    summary="Auto-map CSV columns to standard feature names",
    description=(
        "Attempts to match each item in the template to a column in "
        "``dataset_columns`` using three strategies: exact match, lowercase "
        "match, and snake_case normalisation. "
        "Unmatched **required** features are reported in ``warnings``. "
        "Set ``overwrite=true`` to delete existing mappings before creating new ones."
    ),
)
async def auto_map(
    template_id: str,
    req: AutoMapRequest,
) -> ApiResponse[AutoMapResponse]:
    repo = get_feature_template_repository()
    try:
        result = repo.auto_map(
            template_id=template_id,
            dataset_columns=req.dataset_columns,
            dataset_id=req.dataset_id,
            overwrite=req.overwrite,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ApiResponse[AutoMapResponse](
        success=True,
        message=(
            f"Auto-map complete: {result['mappings_created']} mappings created, "
            f"{len(result['unmapped_required'])} required features unmatched."
        ),
        data=AutoMapResponse(
            template_id=result["template_id"],
            dataset_id=result["dataset_id"],
            mapped=[AutoMapResult(**m) for m in result["mapped"]],
            unmapped_required=result["unmapped_required"],
            unmapped_optional=result["unmapped_optional"],
            warnings=result["warnings"],
            mappings_created=result["mappings_created"],
        ),
    )


__all__ = ["router"]
