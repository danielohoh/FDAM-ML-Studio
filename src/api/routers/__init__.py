"""Public router exports."""
from __future__ import annotations

from src.api.routers.brands import router as brand_router
from src.api.routers.companies import router as company_router
from src.api.routers.datasets import router as dataset_router
from src.api.routers.feature_templates import router as feature_template_router
from src.api.routers.health import router as health_router
from src.api.routers.model_types import router as model_type_router
from src.api.routers.models import router as model_router
from src.api.routers.predictions import router as prediction_router
from src.api.routers.training import router as training_router
from src.api.routers.workspaces import router as workspace_router

__all__ = [
    "brand_router",
    "company_router",
    "dataset_router",
    "feature_template_router",
    "health_router",
    "model_router",
    "model_type_router",
    "prediction_router",
    "training_router",
    "workspace_router",
]
