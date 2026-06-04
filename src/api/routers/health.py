"""GET /health — liveness probe. Excluded from authentication."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from src.api.schemas.common import ApiResponse, HealthResponse
from src.config.constants import APP_VERSION
from src.config.settings import Settings, get_settings

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=ApiResponse[HealthResponse],
    summary="Liveness probe (unauthenticated)",
)
async def health_check(
    settings: Settings = Depends(get_settings),
) -> ApiResponse[HealthResponse]:
    """Return app name, version, and environment — no authentication required."""
    return ApiResponse[HealthResponse](
        success=True,
        message="OK",
        data=HealthResponse(
            status="ok",
            app_name=settings.APP_NAME,
            version=APP_VERSION,
            environment=settings.APP_ENV,
        ),
    )


__all__ = ["router"]
