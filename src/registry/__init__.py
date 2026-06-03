"""FDAM ML Studio - registry package.

Public API for the Phase 1-E model registry layer:

  Model Registry: ModelRecord, get_model, list_models, list_model_versions,
                  promote_to_production, archive_model
  Model Saver:    save_model
  Versioning:     get_next_version
"""
from __future__ import annotations

from src.registry.model_registry import (
    ModelRecord,
    archive_model,
    get_model,
    list_model_versions,
    list_models,
    promote_to_production,
)
from src.registry.model_saver import save_model
from src.registry.versioning import get_next_version

__all__ = [
    # model_registry
    "ModelRecord",
    "archive_model",
    "get_model",
    # versioning
    "get_next_version",
    "list_model_versions",
    "list_models",
    "promote_to_production",
    # model_saver
    "save_model",
]
