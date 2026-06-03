"""FDAM ML Studio - evaluation package.

Public API for the Phase 1-D evaluation layer:

  Evaluator:          evaluate_model, select_best_model, ModelMetrics
  Feature Importance: get_feature_importance, FeatureImportanceRow
"""
from __future__ import annotations

from src.evaluation.evaluator import ModelMetrics, evaluate_model, select_best_model
from src.evaluation.feature_importance import FeatureImportanceRow, get_feature_importance

__all__ = [
    # feature importance
    "FeatureImportanceRow",
    # evaluator
    "ModelMetrics",
    "evaluate_model",
    "get_feature_importance",
    "select_best_model",
]
