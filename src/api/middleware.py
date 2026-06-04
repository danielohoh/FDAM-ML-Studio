"""HTTP middleware registration for the FastAPI app."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config.settings import Settings


def setup_cors(app: FastAPI, settings: Settings) -> None:
    """Register CORSMiddleware using the comma-separated CORS_ORIGINS setting.

    Note: ``allow_origins=["*"]`` is incompatible with ``allow_credentials=True``.
    Always use explicit origins.
    """
    origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


__all__ = ["setup_cors"]
