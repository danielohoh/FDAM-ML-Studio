"""FDAM ML Studio - models package.

Public API for the Phase 1-D model layer:

  Factory:  create_model, FDAMModelError
  Selector: select_models, ModelSelectionError
  Trainer:  train_single, train_all, TrainResult
"""
from __future__ import annotations

from src.models.factory import FDAMModelError, create_model
from src.models.selector import ModelSelectionError, select_models
from src.models.trainer import TrainResult, train_all, train_single

__all__ = [
    # factory
    "FDAMModelError",
    # selector
    "ModelSelectionError",
    # trainer
    "TrainResult",
    "create_model",
    "select_models",
    "train_all",
    "train_single",
]
