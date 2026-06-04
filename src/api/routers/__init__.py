"""Public router exports."""
from __future__ import annotations

from src.api.routers.datasets import router as dataset_router
from src.api.routers.health import router as health_router
from src.api.routers.models import router as model_router
from src.api.routers.predictions import router as prediction_router
from src.api.routers.training import router as training_router

__all__ = [
    "dataset_router",
    "health_router",
    "model_router",
    "prediction_router",
    "training_router",
]
