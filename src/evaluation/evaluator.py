"""Model evaluator: compute task-specific metrics and select the best model.

For classification, all standard metrics are computed; ``roc_auc`` is
attempted and falls back to a warning if ``predict_proba`` is unavailable
or the target has more than two classes without multi-class support.

For anomaly without ground-truth labels, automatic best-model selection is
skipped — the caller should present ``anomaly_ratio`` and ``score_summary``
to a human reviewer instead.

Verification:
    >>> # (see full pipeline example in docs/usage.md)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from src.config.constants import (
    METRIC_F1,
    METRIC_MAE,
    METRIC_RMSE,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
)

# ─── Constants ───────────────────────────────────────────────────────────
_DEFAULT_PRIMARY: dict[str, str] = {
    TASK_CLASSIFICATION: METRIC_F1,
    TASK_REGRESSION: METRIC_RMSE,
    TASK_ANOMALY: "anomaly_ratio",
}

# Metrics where a lower value means a better model
_LOWER_IS_BETTER: frozenset[str] = frozenset({METRIC_MAE, METRIC_RMSE, "mse"})


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class ModelMetrics:
    """Evaluation output for a single trained model.

    Attributes:
        model_key:      Model identifier string.
        task:           Task type string.
        metrics:        Dict of metric name → scalar (or structured value).
        primary_metric: The metric used for best-model comparison.
        primary_value:  Value of ``primary_metric`` (used by
                        :func:`select_best_model`).
        warnings:       Non-fatal issues encountered during evaluation.
    """

    model_key: str
    task: str
    metrics: dict = field(default_factory=dict)
    primary_metric: str = ""
    primary_value: float = 0.0
    warnings: list[str] = field(default_factory=list)


# ─── Per-task evaluation helpers ─────────────────────────────────────────
def _evaluate_classification(
    model,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    model_key: str,
    primary_metric: str,
) -> ModelMetrics:
    y_pred = model.predict(X_test)
    eval_warnings: list[str] = []

    # Basic metrics
    classes = np.unique(np.concatenate([y_test.to_numpy(), y_pred]))
    avg = "binary" if len(classes) == 2 else "weighted"

    metrics: dict = {
        "accuracy": float(accuracy_score(y_test, y_pred)),
        "precision": float(precision_score(y_test, y_pred, average=avg, zero_division=0)),
        "recall": float(recall_score(y_test, y_pred, average=avg, zero_division=0)),
        "f1": float(f1_score(y_test, y_pred, average=avg, zero_division=0)),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
        "class_distribution": {
            str(cls): int((y_test == cls).sum()) for cls in sorted(classes)
        },
    }

    # roc_auc (optional — needs predict_proba)
    try:
        if hasattr(model, "predict_proba"):
            proba = model.predict_proba(X_test)
            if len(classes) == 2:
                auc = roc_auc_score(y_test, proba[:, 1])
            else:
                auc = roc_auc_score(
                    y_test, proba, multi_class="ovr", average="weighted"
                )
            metrics["roc_auc"] = float(auc)
        else:
            eval_warnings.append(
                f"'{model_key}' does not support predict_proba; roc_auc not computed."
            )
    except Exception as exc:
        eval_warnings.append(f"roc_auc computation failed: {exc}")

    primary_value = float(metrics.get(primary_metric, 0.0))
    return ModelMetrics(
        model_key=model_key,
        task=TASK_CLASSIFICATION,
        metrics=metrics,
        primary_metric=primary_metric,
        primary_value=primary_value,
        warnings=eval_warnings,
    )


def _evaluate_regression(
    model,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    model_key: str,
    primary_metric: str,
) -> ModelMetrics:
    y_pred = model.predict(X_test)
    mse = float(mean_squared_error(y_test, y_pred))
    metrics: dict = {
        "mae": float(mean_absolute_error(y_test, y_pred)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(y_test, y_pred)),
    }
    primary_value = float(metrics.get(primary_metric, 0.0))
    return ModelMetrics(
        model_key=model_key,
        task=TASK_REGRESSION,
        metrics=metrics,
        primary_metric=primary_metric,
        primary_value=primary_value,
    )


def _evaluate_anomaly(
    model,
    X_eval: pd.DataFrame,
    model_key: str,
    primary_metric: str,
) -> ModelMetrics:
    eval_warnings: list[str] = []
    predictions = model.predict(X_eval)  # -1 = anomaly, 1 = normal
    anomaly_mask = predictions == -1
    anomaly_count = int(anomaly_mask.sum())
    total = len(predictions)

    # Anomaly scores (negative = more anomalous for both IsoForest and LOF)
    score_summary: dict = {}
    try:
        scores = model.score_samples(X_eval)
        score_summary = {
            "min": float(scores.min()),
            "max": float(scores.max()),
            "mean": float(scores.mean()),
            "std": float(scores.std()),
        }
    except Exception as exc:
        eval_warnings.append(f"score_samples failed: {exc}")

    anomaly_ratio = float(anomaly_count / total) if total > 0 else 0.0
    metrics: dict = {
        "anomaly_count": anomaly_count,
        "anomaly_ratio": anomaly_ratio,
        "total_samples": total,
        "score_summary": score_summary,
    }
    primary_value = float(metrics.get(primary_metric, anomaly_ratio))
    return ModelMetrics(
        model_key=model_key,
        task=TASK_ANOMALY,
        metrics=metrics,
        primary_metric=primary_metric,
        primary_value=primary_value,
        warnings=eval_warnings,
    )


# ─── Public API ──────────────────────────────────────────────────────────
def evaluate_model(
    model,
    X_test: pd.DataFrame,
    y_test: pd.Series | None,
    task: str,
    model_key: str,
    primary_metric: str | None = None,
) -> ModelMetrics:
    """Evaluate a fitted model and return :class:`ModelMetrics`.

    Args:
        model:          Fitted estimator.
        X_test:         Test feature DataFrame.
        y_test:         Test target Series; ``None`` for anomaly.
        task:           Task type string.
        model_key:      Model identifier (stored in result).
        primary_metric: Metric used for best-model comparison.
                        Defaults to task-specific default
                        (``f1``, ``rmse``, ``anomaly_ratio``).

    Returns:
        A :class:`ModelMetrics` instance with all computed metrics.
    """
    pm = primary_metric or _DEFAULT_PRIMARY.get(task, METRIC_F1)

    if task == TASK_CLASSIFICATION:
        if y_test is None:
            raise ValueError("y_test is required for classification evaluation.")
        return _evaluate_classification(model, X_test, y_test, model_key, pm)

    if task == TASK_REGRESSION:
        if y_test is None:
            raise ValueError("y_test is required for regression evaluation.")
        return _evaluate_regression(model, X_test, y_test, model_key, pm)

    if task == TASK_ANOMALY:
        # Evaluate on X_test; fall back to X_test even if empty (caller decides)
        return _evaluate_anomaly(model, X_test, model_key, pm)

    raise ValueError(f"Unsupported task '{task}' for evaluation.")


def select_best_model(
    metrics_list: list[ModelMetrics],
    task: str,
    primary_metric: str | None = None,
) -> ModelMetrics | None:
    """Return the :class:`ModelMetrics` with the best primary metric value.

    For anomaly tasks, returns ``None`` (no automatic selection — human review
    required).

    Args:
        metrics_list:   List of :class:`ModelMetrics` to compare.
        task:           Task type string.
        primary_metric: Override the default comparison metric.

    Returns:
        The best :class:`ModelMetrics`, or ``None`` for anomaly or empty list.
    """
    if task == TASK_ANOMALY or not metrics_list:
        return None

    pm = primary_metric or _DEFAULT_PRIMARY.get(task, METRIC_F1)
    lower_is_better = pm in _LOWER_IS_BETTER

    best: ModelMetrics | None = None
    best_val = float("inf") if lower_is_better else float("-inf")

    for m in metrics_list:
        val = m.primary_value
        if lower_is_better:
            if val < best_val:
                best_val = val
                best = m
        else:
            if val > best_val:
                best_val = val
                best = m

    return best


__all__ = [
    "ModelMetrics",
    "evaluate_model",
    "select_best_model",
]
