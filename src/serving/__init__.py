"""FDAM ML Studio - serving package.

Public API for the Phase 1-F serving layer:

  Predictor:         predict_single, load_model_artifacts,
                     PredictResult, ModelArtifacts, FDAMPredictionError
  Batch Predictor:   predict_batch, BatchPredictResult
  Prediction Logger: log_prediction, PredictionLogEntry
"""
from __future__ import annotations

from src.serving.batch_predictor import BatchPredictResult, predict_batch
from src.serving.prediction_logger import PredictionLogEntry, log_prediction
from src.serving.predictor import (
    FDAMPredictionError,
    ModelArtifacts,
    PredictResult,
    load_model_artifacts,
    predict_single,
)

__all__ = [
    # batch_predictor
    "BatchPredictResult",
    # predictor
    "FDAMPredictionError",
    "ModelArtifacts",
    "PredictResult",
    # prediction_logger
    "PredictionLogEntry",
    "load_model_artifacts",
    "log_prediction",
    "predict_batch",
    "predict_single",
]
