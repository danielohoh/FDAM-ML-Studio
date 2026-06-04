"""Pydantic schemas for the Model Registry API (Phase 2-B-3)."""
from __future__ import annotations

from pydantic import BaseModel


class ModelSummaryResponse(BaseModel):
    """One entry per ``model_name`` in GET /models — grouped summary.

    Aggregated across all versions of one model. ``latest_*`` fields reflect
    the newest version (last in oldest-first ordering). ``production_version``
    is the version string of whichever record currently has
    ``status == "production"``, or ``None`` if no version is in production.
    """

    model_name: str
    task: str
    version_count: int
    latest_version: str
    production_version: str | None
    latest_status: str
    latest_created_at: str
    latest_algorithm: str
    latest_primary_metric: str
    latest_primary_value: float


class ModelVersionResponse(BaseModel):
    """Compact per-version row returned by GET /models/{model_name}."""

    model_name: str
    version: str
    task: str
    algorithm: str
    status: str
    primary_metric: str
    primary_value: float
    metrics: dict
    model_dir: str
    created_at: str


class ModelDetailResponse(BaseModel):
    """Full :class:`~src.registry.model_registry.ModelRecord` view.

    Used by GET /models/{name}/{version} and as the response body for
    POST /models/{name}/{version}/promote and /archive.
    """

    model_name: str
    version: str
    task: str
    algorithm: str
    status: str
    model_dir: str
    primary_metric: str
    primary_value: float
    created_at: str
    metrics: dict
    feature_schema: dict


__all__ = [
    "ModelDetailResponse",
    "ModelSummaryResponse",
    "ModelVersionResponse",
]
