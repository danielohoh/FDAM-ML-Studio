"""Dataset API endpoints (Phase 2-B-1).

Exposes:
  POST   /datasets/upload                     — upload CSV, validate, register
  GET    /datasets                            — list all registered datasets
  GET    /datasets/{dataset_id}               — fetch one registered dataset
  GET    /datasets/{dataset_id}/preview       — first N rows of the CSV

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=True`` via the
router-level ``verify_api_key`` dependency.
"""
from __future__ import annotations

import logging
import uuid
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.datasets import (
    DatasetDetailResponse,
    DatasetListItemResponse,
    DatasetPreviewResponse,
)
from src.config.constants import ALLOWED_EXTENSIONS, SUPPORTED_TASKS
from src.config.settings import Settings, get_settings
from src.datasets.loader import (
    FDAMDatasetError,
    FDAMEmptyFileError,
    FDAMEncodingError,
    FDAMFileSizeError,
    load_csv,
)
from src.datasets.profiler import profile_dataset
from src.datasets.validator import validate_dataset
from src.repositories import get_dataset_repository

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/datasets",
    tags=["Datasets"],
    dependencies=[Depends(verify_api_key)],
)

_CHUNK_SIZE = 64 * 1024  # 64 KB
_PREVIEW_DEFAULT = 10
_PREVIEW_MAX = 100


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _record_to_detail(record) -> DatasetDetailResponse:
    return DatasetDetailResponse(**asdict(record))


def _record_to_list_item(record) -> DatasetListItemResponse:
    return DatasetListItemResponse(
        dataset_id=record.dataset_id,
        dataset_name=record.dataset_name,
        source_type=record.source_type,
        row_count=record.row_count,
        column_count=record.column_count,
        created_at=record.created_at,
        workspace_id=getattr(record, "workspace_id", None),
        company_id=getattr(record, "company_id", None),
        brand_id=getattr(record, "brand_id", None),
        dataset_type=getattr(record, "dataset_type", None),
        model_type_code=getattr(record, "model_type_code", None),
        template_id=getattr(record, "template_id", None),
    )


def _save_upload_with_size_check(
    upload: UploadFile,
    dest: Path,
    max_size_bytes: int,
) -> None:
    """Stream-write upload to ``dest``, aborting with 413 if size exceeds limit.

    Uses the underlying synchronous SpooledTemporaryFile (``upload.file``) to
    read in chunks. Cleans up the partial file on overflow before raising.
    """
    written = 0
    with dest.open("wb") as fh:
        while True:
            chunk = upload.file.read(_CHUNK_SIZE)
            if not chunk:
                break
            written += len(chunk)
            if written > max_size_bytes:
                # Close before unlink on Windows-compat; suppress on POSIX.
                fh.flush()
            if written > max_size_bytes:
                with suppress(OSError):
                    dest.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=(
                        f"Uploaded file exceeds the "
                        f"{max_size_bytes // (1024 * 1024)} MB limit."
                    ),
                )
            fh.write(chunk)


def _cleanup(path: Path) -> None:
    with suppress(OSError):
        path.unlink(missing_ok=True)


def _is_na(value) -> bool:
    import pandas as pd  # local import keeps top-level clean

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _to_python(value):
    """Convert numpy scalar to native Python type for JSON serialisation."""
    if hasattr(value, "item"):
        return value.item()
    return value


# ─── POST /datasets/upload ────────────────────────────────────────────────────


@router.post(
    "/upload",
    response_model=ApiResponse[DatasetDetailResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV file and register it as a dataset",
)
async def upload_dataset(
    file: UploadFile = File(..., description="CSV file to upload (.csv only)"),
    dataset_name: str = Form(..., min_length=1, max_length=200),
    task: str = Form(..., description=f"One of: {SUPPORTED_TASKS}"),
    target: str | None = Form(
        None,
        description="Target column name. Required for classification/regression; "
        "optional for anomaly.",
    ),
    # Phase 6-G: optional workspace context fields
    workspace_id: str | None = Form(None, description="Workspace context (optional)."),
    company_id: str | None = Form(None, description="Company context (optional)."),
    brand_id: str | None = Form(None, description="Brand context (optional)."),
    dataset_type: str | None = Form(None, description="Semantic dataset category (optional)."),
    model_type_code: str | None = Form(None, description="Model type reference (optional)."),
    template_id: str | None = Form(None, description="Feature template reference (optional)."),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[DatasetDetailResponse]:
    """Upload a CSV, profile it, validate it, and register it in the Dataset Registry.

    Returns the full ``DatasetDetailResponse`` wrapped in an ``ApiResponse``
    envelope (HTTP 201). Identical content (same SHA-256) is deduplicated: the
    existing record is returned and the duplicate file is discarded.
    """
    # ── 1. Extension check ────────────────────────────────────────────────
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"Unsupported file extension '{suffix}'. "
                f"Allowed extensions: {ALLOWED_EXTENSIONS}."
            ),
        )

    # ── 2. Save to disk with streaming size check ────────────────────────
    uploads_dir = settings.DATA_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved_path = uploads_dir / f"{uuid.uuid4().hex}.csv"
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    _save_upload_with_size_check(file, saved_path, max_bytes)

    # Preserve the original client filename for the registry response.
    original_filename = file.filename or saved_path.name

    # ── 3. Load into DataFrame ───────────────────────────────────────────
    try:
        df = load_csv(saved_path)
    except FDAMFileSizeError as exc:
        _cleanup(saved_path)
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except (FDAMEncodingError, FDAMEmptyFileError, FDAMDatasetError) as exc:
        _cleanup(saved_path)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    # ── 4. Profile ───────────────────────────────────────────────────────
    profile = profile_dataset(df)

    # ── 5. Validate (task / target) ──────────────────────────────────────
    # Treat empty string as absent target.
    effective_target = target if target else None
    validation = validate_dataset(df, task=task, target=effective_target)
    if not validation.is_valid:
        _cleanup(saved_path)
        detail = "; ".join(validation.errors) or "Dataset validation failed."
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
        )

    # ── 6. Register (SHA-256 dedup inside repository) ────────────────────
    record = get_dataset_repository().register(
        saved_path,
        dataset_name,
        profile,
        workspace_id=workspace_id or None,
        company_id=company_id or None,
        brand_id=brand_id or None,
        dataset_type=dataset_type or None,
        model_type_code=model_type_code or None,
        template_id=template_id or None,
    )

    # Dedup hit: register_dataset returned an existing record whose
    # source_path differs from the file we just wrote → delete duplicate.
    if record.source_path != str(saved_path):
        _cleanup(saved_path)
    else:
        # Fresh registration: patch original_filename so the response reflects
        # what the client sent, not the UUID-based saved filename.
        record.original_filename = original_filename

    return ApiResponse[DatasetDetailResponse](
        success=True,
        message="Dataset registered.",
        data=_record_to_detail(record),
    )


# ─── GET /datasets ────────────────────────────────────────────────────────────


@router.get(
    "",
    response_model=ApiResponse[list[DatasetListItemResponse]],
    summary="List all registered datasets",
)
async def list_all_datasets() -> ApiResponse[list[DatasetListItemResponse]]:
    """Return a compact listing of every dataset in the registry."""
    items = [_record_to_list_item(r) for r in get_dataset_repository().list_all()]
    return ApiResponse[list[DatasetListItemResponse]](
        success=True,
        message="OK",
        data=items,
    )


# ─── GET /datasets/{dataset_id} ───────────────────────────────────────────────


@router.get(
    "/{dataset_id}",
    response_model=ApiResponse[DatasetDetailResponse],
    summary="Get full details of a registered dataset",
)
async def get_dataset(dataset_id: str) -> ApiResponse[DatasetDetailResponse]:
    """Return the full ``DatasetDetailResponse`` for a single dataset by ID."""
    record = get_dataset_repository().get_by_id(dataset_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )
    return ApiResponse[DatasetDetailResponse](
        success=True,
        message="OK",
        data=_record_to_detail(record),
    )


# ─── GET /datasets/{dataset_id}/preview ───────────────────────────────────────


@router.get(
    "/{dataset_id}/preview",
    response_model=ApiResponse[DatasetPreviewResponse],
    summary="Return the first N rows of a registered dataset",
)
async def preview_dataset(
    dataset_id: str,
    limit: int = Query(
        default=_PREVIEW_DEFAULT,
        ge=1,
        le=_PREVIEW_MAX,
        description=f"Number of rows to return (1-{_PREVIEW_MAX}; default {_PREVIEW_DEFAULT}).",
    ),
) -> ApiResponse[DatasetPreviewResponse]:
    """Stream the first ``limit`` rows of the dataset CSV as JSON."""
    record = get_dataset_repository().get_by_id(dataset_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{dataset_id}' not found.",
        )

    source = Path(record.source_path)
    if not source.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Source file for dataset '{dataset_id}' no longer exists on disk: "
                f"'{source}'. The file may have been moved or deleted."
            ),
        )

    try:
        df = load_csv(source)
    except (FDAMDatasetError, FDAMEncodingError, FDAMEmptyFileError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    head = df.head(limit)
    rows = [
        {
            col: (None if _is_na(v) else _to_python(v))
            for col, v in row.items()
        }
        for row in head.to_dict(orient="records")
    ]

    payload = DatasetPreviewResponse(
        dataset_id=record.dataset_id,
        dataset_name=record.dataset_name,
        row_count=record.row_count,
        preview_limit=len(rows),
        columns=list(df.columns),
        rows=rows,
    )
    return ApiResponse[DatasetPreviewResponse](success=True, message="OK", data=payload)


__all__ = ["router"]
