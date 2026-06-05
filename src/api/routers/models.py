"""FastAPI router for the Model Registry API (Phase 2-B-3).

Exposes five endpoints under ``/models``:

- ``GET  /models``                                 — grouped summary, one entry per model_name
- ``GET  /models/{model_name}``                    — list all versions of one model
- ``GET  /models/{model_name}/{version}``          — full ModelRecord detail
- ``POST /models/{model_name}/{version}/promote``  — promote to production (auto-demotes prior)
- ``POST /models/{model_name}/{version}/archive``  — archive (BLOCKED if status=production)

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true`` via the
router-level ``verify_api_key`` dependency.

This is a thin HTTP wrapper: business logic lives in the Repository layer
(see :func:`~src.repositories.get_model_version_repository`).  The ONE policy
enforced here is the "cannot archive production" rule.
"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.models import (
    ModelDetailResponse,
    ModelSummaryResponse,
    ModelVersionResponse,
)
from src.config.constants import STATUS_PRODUCTION
from src.registry.model_registry import ModelRecord
from src.repositories import get_model_version_repository

router = APIRouter(
    prefix="/models",
    tags=["Models"],
    dependencies=[Depends(verify_api_key)],
)


# ─── Converters ──────────────────────────────────────────────────────────────


def _to_detail(rec: ModelRecord) -> ModelDetailResponse:
    """Map a ModelRecord dataclass to the full detail response."""
    return ModelDetailResponse(**asdict(rec))


def _to_version_item(rec: ModelRecord) -> ModelVersionResponse:
    """Map a ModelRecord to a compact list-row response."""
    return ModelVersionResponse(
        model_name=rec.model_name,
        version=rec.version,
        task=rec.task,
        algorithm=rec.algorithm,
        status=rec.status,
        primary_metric=rec.primary_metric,
        primary_value=rec.primary_value,
        metrics=rec.metrics,
        model_dir=rec.model_dir,
        created_at=rec.created_at,
    )


def _group_by_model_name(records: list[ModelRecord]) -> list[ModelSummaryResponse]:
    """Group ``records`` by ``model_name``, preserving insertion order.

    Input contract: ``records`` is oldest-first per :func:`list_models`.

    Algorithm:
      1. Walk ``records`` in order, bucketing into an ordered dict.
         Python 3.7+ guarantees insertion-order iteration, so groups appear
         in first-occurrence order (oldest model first).
      2. Within each bucket, ``versions[-1]`` is the newest record.
      3. ``production_version`` is the version string of whichever record
         has ``status == STATUS_PRODUCTION``, or ``None`` if none exists.
         At most one production exists per model_name (enforced by
         :func:`promote_to_production`'s auto-demotion logic).
    """
    grouped: dict[str, list[ModelRecord]] = {}
    for rec in records:
        grouped.setdefault(rec.model_name, []).append(rec)

    summaries: list[ModelSummaryResponse] = []
    for model_name, versions in grouped.items():
        latest = versions[-1]
        prod = next(
            (v for v in versions if v.status == STATUS_PRODUCTION),
            None,
        )
        summaries.append(
            ModelSummaryResponse(
                model_name=model_name,
                task=latest.task,
                version_count=len(versions),
                latest_version=latest.version,
                production_version=prod.version if prod else None,
                latest_status=latest.status,
                latest_created_at=latest.created_at,
                latest_algorithm=latest.algorithm,
                latest_primary_metric=latest.primary_metric,
                latest_primary_value=latest.primary_value,
            )
        )
    return summaries


def _require_record(model_name: str, version: str) -> ModelRecord:
    """Look up a (model_name, version) record or raise HTTP 404.

    Shared guard used by the detail, archive endpoints (and as belt-and-
    suspenders in archive before the 400 check). Promotes DRY 404 handling.
    """
    repo = get_model_version_repository()
    record = repo.get_by_name_version(model_name, version)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model '{model_name}' version '{version}' not found.",
        )
    return record


# ─── GET /models ─────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[ModelSummaryResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all registered models, grouped by model_name",
    description=(
        "Returns one entry per ``model_name`` with aggregated fields: "
        "``version_count``, ``latest_*`` fields for the newest version, and "
        "``production_version`` (``null`` if no version is in production). "
        "Groups appear in first-occurrence order (oldest model first)."
    ),
)
async def list_all_models() -> ApiResponse[list[ModelSummaryResponse]]:
    """Return the grouped summary of all models."""
    repo = get_model_version_repository()
    return ApiResponse[list[ModelSummaryResponse]](
        success=True,
        message="OK",
        data=_group_by_model_name(repo.list_all()),
    )


# ─── GET /models/{model_name} ────────────────────────────────────────────────


@router.get(
    "/{model_name}",
    response_model=ApiResponse[list[ModelVersionResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all versions of a model",
    description="Returns every version of ``model_name``, oldest first.",
)
async def list_versions(
    model_name: str,
) -> ApiResponse[list[ModelVersionResponse]]:
    """Return all versions of the given model name."""
    repo = get_model_version_repository()
    versions = repo.list_by_name(model_name)
    if not versions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model '{model_name}' not found.",
        )
    return ApiResponse[list[ModelVersionResponse]](
        success=True,
        message="OK",
        data=[_to_version_item(v) for v in versions],
    )


# ─── GET /models/{model_name}/{version} ──────────────────────────────────────


@router.get(
    "/{model_name}/{version}",
    response_model=ApiResponse[ModelDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Get full detail of one model version",
    description=(
        "Returns all 11 ``ModelRecord`` fields including ``metrics`` (task-specific) "
        "and ``feature_schema`` (numeric/categorical/excluded feature lists)."
    ),
)
async def get_model_detail(
    model_name: str,
    version: str,
) -> ApiResponse[ModelDetailResponse]:
    """Return the full ModelRecord for the specified version."""
    record = _require_record(model_name, version)
    return ApiResponse[ModelDetailResponse](
        success=True,
        message="OK",
        data=_to_detail(record),
    )


# ─── POST /models/{model_name}/{version}/promote ─────────────────────────────


@router.post(
    "/{model_name}/{version}/promote",
    response_model=ApiResponse[ModelDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Promote a model version to production",
    description=(
        "Sets ``status=production`` for the target version. Any other version "
        "of the same model currently in production is automatically demoted to "
        "``staging`` by the registry layer."
    ),
)
async def promote_model(
    model_name: str,
    version: str,
) -> ApiResponse[ModelDetailResponse]:
    """Delegate to repository.promote_to_production; map ValueError to 404."""
    repo = get_model_version_repository()
    try:
        record = repo.promote_to_production(model_name, version)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    return ApiResponse[ModelDetailResponse](
        success=True,
        message=f"Promoted '{model_name}' {version} to production.",
        data=_to_detail(record),
    )


# ─── POST /models/{model_name}/{version}/archive ─────────────────────────────


@router.post(
    "/{model_name}/{version}/archive",
    response_model=ApiResponse[ModelDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Archive a model version",
    description=(
        "Sets ``status=archived``. "
        "**Cannot archive a production model** — promote another version first. "
        "Archiving an already-archived version is idempotent (returns 200)."
    ),
)
async def archive_model_endpoint(
    model_name: str,
    version: str,
) -> ApiResponse[ModelDetailResponse]:
    """Enforce the no-archive-production policy, then delegate."""
    existing = _require_record(model_name, version)
    if existing.status == STATUS_PRODUCTION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Cannot archive a production model. "
                "Promote another version to production first."
            ),
        )
    repo = get_model_version_repository()
    record = repo.archive(model_name, version)
    return ApiResponse[ModelDetailResponse](
        success=True,
        message=f"Archived '{model_name}' {version}.",
        data=_to_detail(record),
    )


__all__ = ["router"]
