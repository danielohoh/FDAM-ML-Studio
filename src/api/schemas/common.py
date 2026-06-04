"""Common API envelope schemas shared across all routers."""
from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel

DataT = TypeVar("DataT")


class ApiResponse(BaseModel, Generic[DataT]):
    """Uniform response envelope: every endpoint returns this shape."""

    success: bool
    message: str = "OK"
    data: DataT | None = None
    request_id: str | None = None


class HealthResponse(BaseModel):
    """Payload of GET /health (wrapped by ApiResponse)."""

    status: str  # "ok"
    app_name: str
    version: str
    environment: str


__all__ = ["ApiResponse", "HealthResponse"]
