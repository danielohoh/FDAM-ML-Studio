"""FastAPI router for the Training Job API (Phase 2-B-2).

Exposes three endpoints under ``/training/jobs``:

- ``POST /training/jobs``          — create and run a training job (synchronous)
- ``GET  /training/jobs``          — list all jobs, newest first
- ``GET  /training/jobs/{job_id}`` — get full detail of one job

All endpoints require ``X-API-Key`` authentication when
``ENABLE_API_AUTH=true`` (applied at router level via dependency injection).

This module is a thin HTTP wrapper: all business logic lives in
:mod:`src.api.services.training_service`.
"""
from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.training import (
    TrainingJobDetailResponse,
    TrainingJobListItemResponse,
    TrainingJobRequest,
)
from src.api.services.training_service import (
    DatasetNotFoundError,
    ModelSelectionValidationError,
    get_training_job,
    list_training_jobs,
    run_training_job,
)
from src.config.constants import JOB_SUCCESS
from src.jobs.job_registry import TrainingJobRecord

router = APIRouter(
    prefix="/training/jobs",
    tags=["Training Jobs"],
    dependencies=[Depends(verify_api_key)],
)


# ─── Converters ──────────────────────────────────────────────────────────────

def _to_detail(rec: TrainingJobRecord) -> TrainingJobDetailResponse:
    return TrainingJobDetailResponse(**asdict(rec))


def _to_list_item(rec: TrainingJobRecord) -> TrainingJobListItemResponse:
    return TrainingJobListItemResponse(
        job_id=rec.job_id,
        dataset_id=rec.dataset_id,
        model_name=rec.model_name,
        task=rec.task,
        status=rec.status,
        created_at=rec.created_at,
        finished_at=rec.finished_at,
        result_model_name=rec.result_model_name,
        result_version=rec.result_version,
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post(
    "",
    response_model=ApiResponse[TrainingJobDetailResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create and run a training job",
    description=(
        "Synchronously runs the full ML training pipeline for a registered dataset. "
        "Returns the completed (or failed) job record including model version and metrics. "
        "Set ``promote=true`` to automatically promote the best model to production."
    ),
)
async def create_training_job(
    req: TrainingJobRequest,
) -> ApiResponse[TrainingJobDetailResponse]:
    """Create a training job and run the pipeline synchronously."""
    try:
        record = run_training_job(req)
    except DatasetNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ModelSelectionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    message = (
        "Training job completed."
        if record.status == JOB_SUCCESS
        else f"Training job finished with status '{record.status}'."
    )
    return ApiResponse[TrainingJobDetailResponse](
        success=True,
        message=message,
        data=_to_detail(record),
    )


@router.get(
    "",
    response_model=ApiResponse[list[TrainingJobListItemResponse]],
    status_code=status.HTTP_200_OK,
    summary="List all training jobs",
    description="Returns all training jobs sorted newest-first.",
)
async def list_all_training_jobs() -> ApiResponse[list[TrainingJobListItemResponse]]:
    """Return all training jobs, newest first."""
    records = list_training_jobs()
    return ApiResponse[list[TrainingJobListItemResponse]](
        success=True,
        message="OK",
        data=[_to_list_item(r) for r in records],
    )


@router.get(
    "/{job_id}",
    response_model=ApiResponse[TrainingJobDetailResponse],
    status_code=status.HTTP_200_OK,
    summary="Get training job detail",
    description=(
        "Returns full detail of a training job by ID. "
        "On success, includes ``result_model_name``, ``result_version``, and ``metrics_summary``. "
        "On failure, includes ``error_message``."
    ),
)
async def get_training_job_detail(
    job_id: str,
) -> ApiResponse[TrainingJobDetailResponse]:
    """Return the full detail of a single training job."""
    record = get_training_job(job_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Training job '{job_id}' not found.",
        )
    return ApiResponse[TrainingJobDetailResponse](
        success=True,
        message="OK",
        data=_to_detail(record),
    )


__all__ = ["router"]
