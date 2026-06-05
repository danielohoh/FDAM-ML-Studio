"""FastAPI router for the Prediction API (Phase 2-B-4).

Exposes two endpoints under ``/predict``:

- ``POST /predict/{model_name}``       — single-record JSON inference
- ``POST /predict/{model_name}/batch`` — CSV batch inference (multipart upload)

All endpoints require ``X-API-Key`` when ``ENABLE_API_AUTH=true`` via the
router-level ``verify_api_key`` dependency.

This is a thin HTTP wrapper: all inference logic lives in :mod:`src.serving`.
The ONE concern handled here beyond HTTP mechanics is translating
:class:`~src.serving.predictor.FDAMPredictionError` into the right HTTP status
code (404, 422, or 400) and routing the prediction log call so the resulting
``request_id`` can be included in the response.
"""
from __future__ import annotations

import math
import tempfile
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from src.api.dependencies import verify_api_key
from src.api.schemas.common import ApiResponse
from src.api.schemas.predictions import (
    BatchPredictResponse,
    PredictRequest,
    PredictResponse,
)
from src.config.settings import Settings, get_settings
from src.serving.batch_predictor import predict_batch
from src.serving.prediction_logger import log_prediction
from src.serving.predictor import FDAMPredictionError, predict_single

router = APIRouter(
    prefix="/predict",
    tags=["Predictions"],
    dependencies=[Depends(verify_api_key)],
)

_ALLOWED_BATCH_EXTENSIONS = {".csv"}
_PREVIEW_ROWS = 5


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _map_prediction_error(exc: FDAMPredictionError) -> HTTPException:
    """Translate FDAMPredictionError into the correct HTTPException.

    Mapping (verified against predictor.py error strings):
      - "missing required features" → 422 Unprocessable Entity
      - "not found" / "no production version" → 404 Not Found
      - anything else → 400 Bad Request
    """
    msg = str(exc)
    low = msg.lower()
    if "missing required features" in low:
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=msg,
        )
    if "not found" in low or "no production version" in low:
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=msg,
        )
    return HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=msg,
    )


def _df_to_json_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame rows to JSON-serialisable dicts.

    Handles:
      - ``NaN``        → ``None``
      - numpy scalars  → native Python via ``.item()``
      - other types    → pass-through
    """
    records: list[dict] = []
    for row in df.to_dict(orient="records"):
        clean: dict = {}
        for col, val in row.items():
            if isinstance(val, float) and math.isnan(val):
                clean[col] = None
            elif hasattr(val, "item"):  # numpy scalar (int64, float64, bool_)
                clean[col] = val.item()
            else:
                clean[col] = val
        records.append(clean)
    return records


# ─── POST /predict/{model_name} ──────────────────────────────────────────────


@router.post(
    "/{model_name}",
    response_model=ApiResponse[PredictResponse],
    status_code=status.HTTP_200_OK,
    summary="Single-record prediction",
    description=(
        "Runs synchronous inference on a single feature dict. "
        "When ``log=true`` (default), appends the prediction to "
        "``metadata/prediction_logs.jsonl`` and returns the generated ``request_id``. "
        "Pass ``version`` to target a specific model version; omit to use the "
        "current production version automatically."
    ),
)
async def predict(
    model_name: str,
    req: PredictRequest,
) -> ApiResponse[PredictResponse]:
    """Call predict_single(log=False) then optionally call log_prediction.

    Logging is deferred to the router so we can capture the request_id and
    include it in the HTTP response. The threshold echoed in the response is
    req.threshold (None if the caller did not override it).
    """
    try:
        result = predict_single(
            model_name,
            req.input_data,
            version=req.version,
            threshold=req.threshold,
            log=False,
            caller=req.caller,
        )
    except FDAMPredictionError as exc:
        raise _map_prediction_error(exc) from exc

    request_id: str | None = None
    if req.log:
        request_id = log_prediction(
            model_name=result.model_name,
            version=result.version,
            input_data=req.input_data,
            prediction=result.prediction,
            probability=result.probability,
            score=result.score,
            latency_ms=result.latency_ms,
            caller=req.caller,
        )

    return ApiResponse[PredictResponse](
        success=True,
        message="Prediction complete.",
        data=PredictResponse(
            model_name=result.model_name,
            version=result.version,
            task=result.task,
            prediction=result.prediction,
            prediction_label=result.prediction_label,
            probability=result.probability,
            score=result.score,
            threshold=req.threshold,
            latency_ms=result.latency_ms,
            request_id=request_id,
            warnings=result.warnings,
        ),
    )


# ─── POST /predict/{model_name}/batch ────────────────────────────────────────


@router.post(
    "/{model_name}/batch",
    response_model=ApiResponse[BatchPredictResponse],
    status_code=status.HTTP_200_OK,
    summary="Batch CSV prediction",
    description=(
        "Uploads a CSV file (``multipart/form-data``) and runs inference on every row. "
        "Returns the first 5 rows of the enriched DataFrame as ``preview``. "
        "When ``save_output=true``, writes the full result CSV to "
        "``{OUTPUT_DIR}/predictions/`` and returns its absolute path. "
        "Prediction logging (one summary entry per batch) is handled internally "
        "by the serving layer when ``log=true``."
    ),
)
async def predict_batch_endpoint(
    model_name: str,
    file: UploadFile = File(..., description="CSV file with feature columns."),
    version: str | None = Form(None, description="Model version; None uses production."),
    threshold: float | None = Form(None, description="Override classification threshold."),
    save_output: bool = Form(False, description="Save enriched result CSV to OUTPUT_DIR/predictions/."),
    log: bool = Form(True, description="Log a batch summary entry to prediction_logs.jsonl."),
    caller: str = Form("api", description="Caller identifier for logging."),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[BatchPredictResponse]:
    """Stream upload to a temp file, call predict_batch, then clean up."""
    # 1. Extension guard
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in _ALLOWED_BATCH_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file extension '{suffix}'. Only .csv files are accepted.",
        )

    # 2. Normalise empty version string to None
    effective_version = version or None

    # 3. Persist upload to a named temp file (predict_batch expects a path)
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        result = predict_batch(
            model_name,
            tmp_path,
            version=effective_version,
            threshold=threshold,
            save_output=save_output,
            output_dir=settings.OUTPUT_DIR / "predictions",
            log=log,
            caller=caller,
        )
    except FDAMPredictionError as exc:
        raise _map_prediction_error(exc) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    preview = _df_to_json_records(result.result_df.head(_PREVIEW_ROWS))

    return ApiResponse[BatchPredictResponse](
        success=True,
        message=f"Batch prediction complete. {result.n_rows} rows processed.",
        data=BatchPredictResponse(
            model_name=result.model_name,
            version=result.version,
            n_rows=result.n_rows,
            output_path=result.output_path,
            preview=preview,
        ),
    )


# ─── GET /predict/outputs/{filename} ─────────────────────────────────────────


@router.get(
    "/outputs/{filename}",
    summary="Download a saved prediction CSV",
    description=(
        "Returns a previously saved batch-prediction CSV file. "
        "The ``filename`` must match a file inside ``{OUTPUT_DIR}/predictions/``."
    ),
    responses={
        200: {"content": {"text/csv": {}}, "description": "CSV file download"},
        404: {"description": "File not found"},
    },
)
async def download_prediction_csv(
    filename: str,
    settings: Settings = Depends(get_settings),
) -> FileResponse:
    """Serve a saved prediction CSV as a download."""
    # Sanitise: only allow the basename — block directory traversal
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction output not found: {filename}",
        )

    file_path = settings.OUTPUT_DIR / "predictions" / safe_name
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction output not found: {filename}",
        )

    return FileResponse(
        path=str(file_path),
        filename=safe_name,
        media_type="text/csv",
    )


__all__ = ["router"]
