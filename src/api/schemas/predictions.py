"""Pydantic schemas for the Prediction API (Phase 2-B-4)."""
from __future__ import annotations

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    """Request body for POST /predict/{model_name}."""

    input_data: dict = Field(
        ...,
        description="Feature key-value pairs matching the model's expected schema.",
    )
    version: str | None = Field(
        None,
        description="Specific model version to use. None means use the production version.",
    )
    threshold: float | None = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Override the saved classification decision threshold (0.0-1.0).",
    )
    log: bool = Field(
        True,
        description="When true, appends the prediction to metadata/prediction_logs.jsonl.",
    )
    caller: str = Field(
        "api",
        description="Caller identifier recorded in the prediction log.",
    )


class PredictResponse(BaseModel):
    """Response body for POST /predict/{model_name}."""

    model_name: str
    version: str
    task: str
    prediction: float           # int or float; JSON-serialised as a number
    prediction_label: str | None
    probability: float | None
    score: float | None
    threshold: float | None     # echoes req.threshold if provided; else None
    latency_ms: float
    request_id: str | None      # populated only when log=True
    warnings: list[str]


class BatchPredictResponse(BaseModel):
    """Response body for POST /predict/{model_name}/batch."""

    model_name: str
    version: str
    n_rows: int
    output_path: str | None     # path to saved CSV; None when save_output=False
    preview: list[dict]         # first 5 rows of the result DataFrame (JSON-safe)


__all__ = [
    "BatchPredictResponse",
    "PredictRequest",
    "PredictResponse",
]
