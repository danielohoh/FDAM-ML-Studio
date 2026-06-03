"""Model factory: create sklearn-compatible model instances by key.

Each model is created fresh (unfitted) with sensible defaults and a
fixed ``random_state`` for reproducibility. Verbose/logging output is
suppressed by default so training does not pollute stdout.

Verification:
    >>> from src.models.factory import create_model
    >>> m = create_model("classification", "random_forest")
    >>> hasattr(m, "fit")
    True
"""
from __future__ import annotations

from src.config.constants import (
    ANOMALY_MODELS,
    CLASSIFICATION_MODELS,
    DEFAULT_RANDOM_STATE,
    MODEL_CATBOOST,
    MODEL_ISOLATION_FOREST,
    MODEL_LIGHTGBM,
    MODEL_LINEAR_REGRESSION,
    MODEL_LOF,
    MODEL_LOGISTIC_REGRESSION,
    MODEL_ONE_CLASS_SVM,
    MODEL_RANDOM_FOREST,
    MODEL_XGBOOST,
    REGRESSION_MODELS,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
)


# ─── Exceptions ──────────────────────────────────────────────────────────
class FDAMModelError(Exception):
    """Raised when model creation fails (unknown key or missing dependency)."""


# ─── Supported model map ─────────────────────────────────────────────────
_TASK_MODEL_KEYS: dict[str, list[str]] = {
    TASK_CLASSIFICATION: CLASSIFICATION_MODELS,
    TASK_REGRESSION: REGRESSION_MODELS,
    TASK_ANOMALY: ANOMALY_MODELS,
}


# ─── Factory ─────────────────────────────────────────────────────────────
def create_model(
    task: str,
    model_key: str,
    random_state: int = DEFAULT_RANDOM_STATE,
):
    """Create an unfitted model instance for the given task and model key.

    Args:
        task:         One of ``"classification"``, ``"regression"``, or ``"anomaly"``.
        model_key:    Model identifier as defined in :mod:`src.config.constants`.
        random_state: Random seed for reproducibility.

    Returns:
        An unfitted scikit-learn-compatible estimator.

    Raises:
        FDAMModelError: The ``model_key`` is not supported for the given ``task``,
                        or a required optional dependency is not installed.
    """
    allowed = _TASK_MODEL_KEYS.get(task, [])
    if model_key not in allowed:
        raise FDAMModelError(
            f"Model '{model_key}' is not supported for task '{task}'. "
            f"Supported models: {allowed}."
        )

    rs = random_state

    try:
        # ── Classification ───────────────────────────────────────────────
        if task == TASK_CLASSIFICATION:
            if model_key == MODEL_LOGISTIC_REGRESSION:
                from sklearn.linear_model import LogisticRegression

                return LogisticRegression(
                    random_state=rs, max_iter=1000, solver="lbfgs",
                    class_weight="balanced",
                )
            if model_key == MODEL_RANDOM_FOREST:
                from sklearn.ensemble import RandomForestClassifier

                return RandomForestClassifier(
                    random_state=rs, n_estimators=100, n_jobs=-1,
                    class_weight="balanced",
                )
            if model_key == MODEL_LIGHTGBM:
                from lightgbm import LGBMClassifier

                return LGBMClassifier(
                    random_state=rs, n_estimators=100, verbose=-1
                )
            if model_key == MODEL_XGBOOST:
                from xgboost import XGBClassifier

                return XGBClassifier(
                    random_state=rs, n_estimators=100, verbosity=0,
                    eval_metric="logloss", use_label_encoder=False,
                )
            if model_key == MODEL_CATBOOST:
                from catboost import CatBoostClassifier

                return CatBoostClassifier(
                    random_seed=rs, iterations=100, verbose=0
                )

        # ── Regression ───────────────────────────────────────────────────
        if task == TASK_REGRESSION:
            if model_key == MODEL_RANDOM_FOREST:
                from sklearn.ensemble import RandomForestRegressor

                return RandomForestRegressor(
                    random_state=rs, n_estimators=100, n_jobs=-1
                )
            if model_key == MODEL_LIGHTGBM:
                from lightgbm import LGBMRegressor

                return LGBMRegressor(
                    random_state=rs, n_estimators=100, verbose=-1
                )
            if model_key == MODEL_XGBOOST:
                from xgboost import XGBRegressor

                return XGBRegressor(
                    random_state=rs, n_estimators=100, verbosity=0
                )
            if model_key == MODEL_CATBOOST:
                from catboost import CatBoostRegressor

                return CatBoostRegressor(
                    random_seed=rs, iterations=100, verbose=0
                )
            if model_key == MODEL_LINEAR_REGRESSION:
                from sklearn.linear_model import LinearRegression

                return LinearRegression()

        # ── Anomaly ──────────────────────────────────────────────────────
        if task == TASK_ANOMALY:
            if model_key == MODEL_ISOLATION_FOREST:
                from sklearn.ensemble import IsolationForest

                return IsolationForest(random_state=rs, n_estimators=100)
            if model_key == MODEL_LOF:
                from sklearn.neighbors import LocalOutlierFactor

                # novelty=True enables predict() on new data (required for evaluation)
                return LocalOutlierFactor(novelty=True, n_neighbors=20)
            if model_key == MODEL_ONE_CLASS_SVM:
                from sklearn.svm import OneClassSVM

                return OneClassSVM(kernel="rbf", nu=0.05)

    except ImportError as exc:
        raise FDAMModelError(
            f"Optional dependency required for '{model_key}' is not installed. "
            f"Install it and retry. Original error: {exc}"
        ) from exc

    # Should not reach here if allowed list is in sync with factory logic
    raise FDAMModelError(
        f"Model '{model_key}' is listed as supported for '{task}' but "
        "has no factory implementation. This is a bug."
    )


__all__ = [
    "FDAMModelError",
    "create_model",
]
