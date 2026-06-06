"""Pydantic schemas for the Training Job API (Phase 2-B-2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class TrainingJobRequest(BaseModel):
    """Request body for POST /training/jobs."""

    dataset_id: str = Field(..., min_length=1, description="ID of a registered dataset (ds_YYYYMMDD_NNNN).")
    model_name: str = Field(..., min_length=1, max_length=200, description="Human-readable name for the trained model.")
    task: Literal["classification", "regression", "anomaly"] = Field(..., description="ML task type.")
    target: str | None = Field(default=None, description="Target column name. Required for classification and regression.")
    models: list[str] | None = Field(default=None, description="Model keys to train. None means auto-select all defaults for the task.")
    primary_metric: str | None = Field(default=None, description="Primary comparison metric. Uses task default if omitted.")
    threshold: float = Field(default=0.5, ge=0.0, le=1.0, description="Classification decision threshold.")
    promote: bool = Field(default=False, description="Promote the best model to production after training.")
    # Phase 6-G: optional workspace context (all fields ignored if omitted — backward compat)
    workspace_id: str | None = Field(default=None, description="Workspace context (optional).")
    company_id: str | None = Field(default=None, description="Company context (optional).")
    brand_id: str | None = Field(default=None, description="Brand context (optional).")
    model_type_code: str | None = Field(default=None, description="Model type code (optional).")
    template_id: str | None = Field(default=None, description="Feature template ID (optional). Provides task/target hints.")

    @model_validator(mode="after")
    def _require_target_for_supervised_tasks(self) -> TrainingJobRequest:
        if self.task in {"classification", "regression"} and (
            self.target is None or not self.target.strip()
        ):
            raise ValueError(
                f"'target' is required for task '{self.task}'. "
                "Provide the name of the target column."
            )
        return self


class TrainingJobDetailResponse(BaseModel):
    """Full detail of a single training job."""

    job_id: str
    dataset_id: str
    model_name: str
    task: str
    target: str | None
    selected_models: list[str]
    primary_metric: str | None
    threshold: float
    promote: bool
    status: str
    created_at: str
    started_at: str | None
    finished_at: str | None
    error_message: str | None
    result_model_name: str | None
    result_version: str | None
    metrics_summary: dict | None
    # Phase 6-G: optional workspace context fields (None for pre-6G jobs)
    workspace_id: str | None = None
    company_id: str | None = None
    brand_id: str | None = None
    model_type_code: str | None = None
    template_id: str | None = None


class TrainingJobListItemResponse(BaseModel):
    """Compact representation for listing training jobs."""

    job_id: str
    dataset_id: str
    model_name: str
    task: str
    status: str
    created_at: str
    finished_at: str | None
    result_model_name: str | None
    result_version: str | None


__all__ = [
    "TrainingJobDetailResponse",
    "TrainingJobListItemResponse",
    "TrainingJobRequest",
]
