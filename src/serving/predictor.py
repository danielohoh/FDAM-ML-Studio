"""Model loader and single-record predictor.

Loads a trained model from disk (via Model Registry) and runs inference
on a single feature dict.  Optionally logs the prediction to
``metadata/prediction_logs.jsonl``.

Model lookup order:

1. If ``version`` is given → load that specific version.
2. If ``version`` is ``None`` → find the ``production`` version for
   ``model_name`` in the Model Registry.
3. Neither found → :class:`FDAMPredictionError`.

Input validation:

- All columns in ``features.json`` must be present in the input dict.
- Extra columns are silently ignored (with a warning).
- Missing columns → :class:`FDAMPredictionError` with the column names.

Verification:
    >>> from src.serving.predictor import predict_single
    >>> # (requires a saved + promoted model — see Phase 1-F smoke test)
"""
from __future__ import annotations

import contextlib
import json
import time
from dataclasses import dataclass, field
from typing import Any

import joblib
import pandas as pd

from src.config.constants import (
    STATUS_PRODUCTION,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
)
from src.config.settings import get_settings

# get_model_version_repository is imported lazily inside load_model_artifacts()
# to avoid a circular import:
#   src.repositories → prediction_log_repo → prediction_logger → serving.__init__
#   → batch_predictor → predictor → src.repositories


# ─── Exceptions ──────────────────────────────────────────────────────────
class FDAMPredictionError(Exception):
    """Raised when prediction cannot proceed due to input or model issues."""


# ─── Model artifacts ─────────────────────────────────────────────────────
@dataclass
class ModelArtifacts:
    """In-memory representation of a loaded model and its metadata.

    Attributes:
        model_name:           Model identifier.
        version:              Loaded version string.
        task:                 Task type (``"classification"``, …).
        algorithm:            Algorithm key.
        threshold:            Default classification threshold.
        feature_names:        Ordered feature column names (for alignment).
        numeric_features:     Numeric feature names.
        categorical_features: Categorical feature names.
        label_info:           Target label metadata (classification only).
        config:               Full ``config.json`` dict.
        model:                Fitted sklearn-compatible estimator.
    """

    model_name: str
    version: str
    task: str
    algorithm: str
    threshold: float
    feature_names: list[str]
    numeric_features: list[str]
    categorical_features: list[str]
    label_info: dict | None
    config: dict
    model: Any


# ─── Prediction result ───────────────────────────────────────────────────
@dataclass
class PredictResult:
    """Output of :func:`predict_single`.

    Attributes:
        model_name:       Model identifier.
        version:          Model version used.
        task:             Task type string.
        prediction:       Predicted class (int) or value (float).
        prediction_label: Human-readable class label when available.
        probability:      Predicted probability for the positive class
                          (binary classification only).
        score:            Anomaly score (anomaly models only).
        warnings:         Non-fatal warnings produced during inference.
        latency_ms:       End-to-end inference latency.
    """

    model_name: str
    version: str
    task: str
    prediction: int | float
    prediction_label: str | None = None
    probability: float | None = None
    score: float | None = None
    warnings: list[str] = field(default_factory=list)
    latency_ms: float = 0.0


# ─── Model loader ────────────────────────────────────────────────────────
def load_model_artifacts(
    model_name: str,
    version: str | None = None,
) -> ModelArtifacts:
    """Load a model and its metadata from the artifact directory.

    Args:
        model_name: Model identifier to look up.
        version:    Specific version to load.  When ``None``, the current
                    ``production`` version is used.

    Returns:
        Populated :class:`ModelArtifacts`.

    Raises:
        FDAMPredictionError: Model not found, no production version exists,
                             or artifact files are missing.
    """
    settings = get_settings()

    # ── Resolve version ──────────────────────────────────────────────────
    if version is None:
        from src.repositories import get_model_version_repository  # lazy import
        _model_repo = get_model_version_repository()
        records = _model_repo.list_by_name(model_name)
        production = [r for r in records if r.status == STATUS_PRODUCTION]
        if not production:
            raise FDAMPredictionError(
                f"No production version found for model '{model_name}'. "
                "Promote a version first with promote_to_production()."
            )
        resolved_version = production[0].version
    else:
        resolved_version = version

    # ── Locate artifact directory ────────────────────────────────────────
    model_dir = settings.MODEL_DIR / model_name / resolved_version
    if not model_dir.is_dir():
        raise FDAMPredictionError(
            f"Artifact directory not found: '{model_dir}'. "
            f"Ensure model '{model_name}/{resolved_version}' was saved correctly."
        )

    # ── Load required files ──────────────────────────────────────────────
    joblib_path = model_dir / "model.joblib"
    config_path = model_dir / "config.json"
    features_path = model_dir / "features.json"

    for p in (joblib_path, config_path, features_path):
        if not p.exists():
            raise FDAMPredictionError(
                f"Required artifact '{p.name}' not found in '{model_dir}'."
            )

    fitted_model = joblib.load(joblib_path)
    config: dict = json.loads(config_path.read_text(encoding="utf-8"))
    features: dict = json.loads(features_path.read_text(encoding="utf-8"))

    # ── Load optional label_info ─────────────────────────────────────────
    label_info: dict | None = None
    label_path = model_dir / "label_info.json"
    if label_path.exists():
        label_info = json.loads(label_path.read_text(encoding="utf-8"))

    # ── Resolve feature_names order ──────────────────────────────────────
    feature_names: list[str] = features.get("feature_names") or (
        features.get("numeric_features", []) + features.get("categorical_features", [])
    )

    return ModelArtifacts(
        model_name=model_name,
        version=resolved_version,
        task=config.get("task", ""),
        algorithm=config.get("algorithm", ""),
        threshold=float(config.get("threshold", 0.5)),
        feature_names=feature_names,
        numeric_features=features.get("numeric_features", []),
        categorical_features=features.get("categorical_features", []),
        label_info=label_info,
        config=config,
        model=fitted_model,
    )


# ─── Input preparation ───────────────────────────────────────────────────
def _prepare_input(
    input_data: dict,
    artifacts: ModelArtifacts,
) -> tuple[pd.DataFrame, list[str]]:
    """Validate input dict and build a correctly-ordered feature DataFrame.

    Returns:
        (DataFrame with one row, list of warning strings)
    """
    required = set(artifacts.feature_names)
    provided = set(input_data.keys())

    missing = sorted(required - provided)
    if missing:
        raise FDAMPredictionError(
            f"Missing required features: {missing}. "
            f"The model '{artifacts.model_name}' expects: {sorted(required)}."
        )

    extra = sorted(provided - required)
    warnings: list[str] = []
    if extra:
        warnings.append(
            f"Extra features ignored during prediction: {extra}."
        )

    # Build in the correct column order
    row = {col: input_data.get(col) for col in artifacts.feature_names}
    df = pd.DataFrame([row])

    # Coerce numeric features to float, fill missing with 0.0
    for col in artifacts.numeric_features:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    # Coerce categorical features: already-encoded floats pass through;
    # string values are mapped to -1.0 (OrdinalEncoder unknown sentinel)
    for col in artifacts.categorical_features:
        if col in df.columns:
            val = df[col].iloc[0]
            if isinstance(val, str):
                df[col] = -1.0
            else:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(-1.0)

    return df, warnings


# ─── Single predictor ────────────────────────────────────────────────────
def predict_single(
    model_name: str,
    input_data: dict,
    *,
    version: str | None = None,
    threshold: float | None = None,
    log: bool = True,
    caller: str = "local",
) -> PredictResult:
    """Run single-record inference against a loaded model.

    Args:
        model_name:  Model to use.
        input_data:  Feature dict matching the model's expected features.
        version:     Specific version to load; ``None`` uses production.
        threshold:   Override the saved classification threshold.
        log:         When ``True``, appends to the prediction log file.
        caller:      Identifier stored in the prediction log.

    Returns:
        A :class:`PredictResult` with prediction and optional probability/score.
    """
    start = time.perf_counter()

    artifacts = load_model_artifacts(model_name, version)
    X, warn = _prepare_input(input_data, artifacts)

    # ── Run inference ────────────────────────────────────────────────────
    raw_pred = artifacts.model.predict(X)[0]
    probability: float | None = None
    score: float | None = None
    prediction_label: str | None = None

    if artifacts.task == TASK_CLASSIFICATION:
        t = threshold if threshold is not None else artifacts.threshold
        if hasattr(artifacts.model, "predict_proba"):
            proba = artifacts.model.predict_proba(X)[0]
            if len(proba) == 2:
                probability = float(proba[1])
                # Re-apply threshold
                raw_pred = int(probability >= t)
        prediction = int(raw_pred)

        # Decode label if label_info available
        if artifacts.label_info:
            classes = artifacts.label_info.get("classes", [])
            if prediction < len(classes):
                prediction_label = str(classes[prediction])

    elif artifacts.task == TASK_ANOMALY:
        prediction = int(raw_pred)  # -1 or 1 from sklearn
        prediction_label = "anomaly" if prediction == -1 else "normal"
        if hasattr(artifacts.model, "score_samples"):
            with contextlib.suppress(Exception):
                score = float(artifacts.model.score_samples(X)[0])

    else:
        prediction = float(raw_pred)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

    result = PredictResult(
        model_name=artifacts.model_name,
        version=artifacts.version,
        task=artifacts.task,
        prediction=prediction,
        prediction_label=prediction_label,
        probability=probability,
        score=score,
        warnings=warn,
        latency_ms=elapsed_ms,
    )

    if log:
        from src.serving.prediction_logger import log_prediction as _log

        _log(
            model_name=artifacts.model_name,
            version=artifacts.version,
            input_data=input_data,
            prediction=prediction,
            probability=probability,
            score=score,
            latency_ms=elapsed_ms,
            caller=caller,
        )

    return result


__all__ = [
    "FDAMPredictionError",
    "ModelArtifacts",
    "PredictResult",
    "load_model_artifacts",
    "predict_single",
]
