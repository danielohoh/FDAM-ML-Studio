"""Pydantic response schemas for the Dataset API (Phase 2-B-1).

These schemas wrap dataclass payloads from ``src.datasets.registry`` into
JSON-serializable models. They live inside the ``ApiResponse[T]`` envelope
defined in :mod:`src.api.schemas.common`.
"""
from __future__ import annotations

import warnings

from pydantic import BaseModel, Field


class DatasetListItemResponse(BaseModel):
    """Compact row for GET /datasets list view."""

    dataset_id: str
    dataset_name: str
    source_type: str
    row_count: int
    column_count: int
    created_at: str
    # Phase 6-G: optional workspace context fields (None for pre-6G datasets)
    workspace_id: str | None = None
    company_id: str | None = None
    brand_id: str | None = None
    dataset_type: str | None = None
    model_type_code: str | None = None
    template_id: str | None = None


# Pydantic v2 compat: "schema_json" was a v1 classmethod on BaseModel; the
# field name is intentional here and shadows only the deprecated compat method.
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", message=r'Field name "schema_json"', category=UserWarning)

    class DatasetDetailResponse(BaseModel):
        """Full record returned by POST /datasets/upload and GET /datasets/{id}."""

        dataset_id: str
        dataset_name: str
        source_type: str
        source_path: str
        original_filename: str
        file_hash: str
        row_count: int
        column_count: int
        schema_json: dict[str, str]
        missing_summary: dict[str, float]
        created_at: str
        created_by: str
        # Phase 6-G: optional workspace context fields (None for pre-6G datasets)
        workspace_id: str | None = None
        company_id: str | None = None
        brand_id: str | None = None
        dataset_type: str | None = None
        model_type_code: str | None = None
        template_id: str | None = None


class DatasetPreviewResponse(BaseModel):
    """First N rows returned by GET /datasets/{id}/preview."""

    dataset_id: str
    dataset_name: str
    row_count: int = Field(..., description="Total rows in the dataset")
    preview_limit: int = Field(..., description="Number of rows actually returned")
    columns: list[str]
    rows: list[dict]


__all__ = [
    "DatasetDetailResponse",
    "DatasetListItemResponse",
    "DatasetPreviewResponse",
]
