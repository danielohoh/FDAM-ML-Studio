"""Model trainer: fit one or many models, capturing timing and errors.

Each model is trained via :func:`train_single`. :func:`train_all` wraps
multiple single-model calls and continues training even when individual
models fail — failed models record an error message and return ``model=None``
instead of raising.

Anomaly models are fitted without ``y`` (unsupervised).

Verification:
    >>> from src.models.factory import create_model
    >>> from src.models.trainer import train_single
    >>> import pandas as pd, numpy as np
    >>> X = pd.DataFrame({"f": np.random.rand(50)})
    >>> y = pd.Series([0]*40 + [1]*10, name="t")
    >>> model = create_model("classification", "logistic_regression")
    >>> r = train_single("logistic_regression", model, X, y, "classification")
    >>> r.error_message is None
    True
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import pandas as pd

from src.config.constants import DEFAULT_RANDOM_STATE, TASK_ANOMALY
from src.models.factory import create_model


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class TrainResult:
    """Outcome of a single model training run.

    Attributes:
        model_key:      Identifier string (e.g. ``"random_forest"``).
        model:          Fitted estimator, or ``None`` if training failed.
        fit_time_sec:   Wall-clock seconds for ``.fit()``.
        error_message:  Exception string when training failed, else ``None``.
    """

    model_key: str
    model: Any  # fitted estimator or None
    fit_time_sec: float
    error_message: str | None = None

    @property
    def success(self) -> bool:
        """``True`` iff training completed without error."""
        return self.error_message is None


# ─── Single-model training ───────────────────────────────────────────────
def train_single(
    model_key: str,
    model: Any,
    X_train: pd.DataFrame,
    y_train: pd.Series | None,
    task: str,
) -> TrainResult:
    """Fit a single model and return a :class:`TrainResult`.

    Args:
        model_key:  Model identifier (stored in :class:`TrainResult`).
        model:      Unfitted sklearn-compatible estimator.
        X_train:    Training feature DataFrame.
        y_train:    Training target Series; ``None`` for anomaly tasks.
        task:       Task type string (used to decide whether to pass ``y``).

    Returns:
        A :class:`TrainResult`.  If training raises, ``model=None`` and
        ``error_message`` is populated — no exception propagates.
    """
    start = time.perf_counter()
    try:
        if task == TASK_ANOMALY or y_train is None:
            model.fit(X_train)
        else:
            model.fit(X_train, y_train)
        elapsed = time.perf_counter() - start
        return TrainResult(
            model_key=model_key,
            model=model,
            fit_time_sec=round(elapsed, 4),
        )
    except Exception as exc:
        elapsed = time.perf_counter() - start
        return TrainResult(
            model_key=model_key,
            model=None,
            fit_time_sec=round(elapsed, 4),
            error_message=str(exc),
        )


# ─── Multi-model training ─────────────────────────────────────────────────
def train_all(
    task: str,
    model_keys: list[str],
    X_train: pd.DataFrame,
    y_train: pd.Series | None = None,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> list[TrainResult]:
    """Train every model in ``model_keys`` and return all results.

    Training continues even when individual models fail.  Use
    ``result.success`` to filter successful fits.

    Args:
        task:         Task type string.
        model_keys:   List of model keys to train (from :func:`select_models`).
        X_train:      Training feature DataFrame.
        y_train:      Training target Series; ``None`` for anomaly.
        random_state: Seed forwarded to :func:`~src.models.factory.create_model`.

    Returns:
        One :class:`TrainResult` per key, in the same order as ``model_keys``.
    """
    results: list[TrainResult] = []
    for key in model_keys:
        try:
            model = create_model(task, key, random_state=random_state)
        except Exception as exc:
            results.append(
                TrainResult(
                    model_key=key,
                    model=None,
                    fit_time_sec=0.0,
                    error_message=f"Model creation failed: {exc}",
                )
            )
            continue
        result = train_single(key, model, X_train, y_train, task)
        results.append(result)
    return results


__all__ = [
    "TrainResult",
    "train_all",
    "train_single",
]
