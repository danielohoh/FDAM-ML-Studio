"""FastAPI application factory for FDAM ML Studio."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.api.middleware import setup_cors
from src.api.routers import (
    brand_router,
    company_router,
    dataset_router,
    feature_template_router,
    health_router,
    model_router,
    model_type_router,
    prediction_router,
    training_router,
    workspace_router,
)
from src.api.schemas.common import ApiResponse
from src.config.constants import APP_VERSION
from src.config.settings import get_settings

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build a FastAPI instance with middleware, exception handlers, and routers."""
    settings = get_settings()

    app = FastAPI(
        title="FDAM ML Studio API",
        version=APP_VERSION,
        description=(
            "Internal ML platform API for FDAM. "
            "Supports dataset management, model training, versioned model registry, "
            "and single-record / batch prediction serving. "
            "Phase 6-C adds Workspace / Company / Brand / ModelType management APIs."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # 1) Middleware — must be registered before routers
    setup_cors(app, settings)

    # 2) Exception handlers
    _register_exception_handlers(app)

    # 3) Routers
    app.include_router(health_router)      # /health — unauthenticated
    app.include_router(dataset_router)     # /datasets/*
    app.include_router(training_router)    # /training/jobs/*
    app.include_router(model_router)       # /models/*
    app.include_router(prediction_router)  # /predict/*
    # Phase 6-C: Workspace / Company / Brand / ModelType management
    app.include_router(workspace_router)        # /workspaces/*
    app.include_router(company_router)          # /companies/* + /companies/{id}/brands
    app.include_router(brand_router)            # /brands/*
    app.include_router(model_type_router)       # /model-types/*
    # Phase 6-D: Feature Template management
    app.include_router(feature_template_router) # /feature-templates/*

    return app


def _register_exception_handlers(app: FastAPI) -> None:
    """Attach uniform JSON error handlers to the app."""

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        body = ApiResponse[Any](success=False, message=str(exc.detail), data=None)
        # Forward WWW-Authenticate and other headers from the original exception
        headers: dict[str, str] = getattr(exc, "headers", None) or {}
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        errors = [
            {
                "field": ".".join(str(p) for p in err.get("loc", [])),
                "message": err.get("msg", ""),
            }
            for err in exc.errors()
        ]
        body = ApiResponse[Any](success=False, message="Validation error", data=errors)
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception(
            "Unhandled exception on %s %s",
            request.method,
            request.url.path,
        )
        body = ApiResponse[Any](success=False, message="Internal server error", data=None)
        return JSONResponse(status_code=500, content=body.model_dump())


# Module-level app instance — used by ``uvicorn src.api.main:app``
app = create_app()


__all__ = ["app", "create_app"]
