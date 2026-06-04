"""FastAPI dependencies: settings injection and X-API-Key authentication."""
from __future__ import annotations

import secrets

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader

from src.config.settings import Settings, get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_settings),
) -> str | None:
    """Validate the X-API-Key header when authentication is enabled.

    - If ENABLE_API_AUTH is False, the dependency is a no-op (returns None).
    - If True, missing or mismatched keys → HTTP 401 with WWW-Authenticate: APIKey.

    Uses ``secrets.compare_digest`` to prevent timing attacks.
    """
    if not settings.ENABLE_API_AUTH:
        return None

    if api_key is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key header required",
            headers={"WWW-Authenticate": "APIKey"},
        )

    if not secrets.compare_digest(api_key, settings.FDAM_ML_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "APIKey"},
        )

    return api_key


__all__ = ["api_key_header", "get_settings", "verify_api_key"]
