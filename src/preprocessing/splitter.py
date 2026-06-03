"""Train/test splitter with task-aware stratification.

For classification tasks, stratified splitting is attempted first; if it
fails (too few samples per class), the split falls back to random and a
warning is recorded. Regression uses plain random splitting. Anomaly
detection returns the full dataset as training data and an empty DataFrame
as the test set.

Verification:
    >>> from src.preprocessing.splitter import split_dataset
    >>> import pandas as pd, numpy as np
    >>> X = pd.DataFrame({"f": np.arange(100)})
    >>> y = pd.Series([0]*80 + [1]*20, name="label")
    >>> r = split_dataset(X, y, "classification")
    >>> r.X_train.shape, r.X_test.shape, r.stratified
    ((80, 1), (20, 1), True)
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from sklearn.model_selection import train_test_split

from src.config.constants import (
    DEFAULT_RANDOM_STATE,
    DEFAULT_TEST_RATIO,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
)


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class SplitResult:
    """Output of :func:`split_dataset`.

    Attributes:
        X_train:    Training feature DataFrame.
        X_test:     Test feature DataFrame (empty for anomaly tasks).
        y_train:    Training target Series, or ``None`` for anomaly.
        y_test:     Test target Series, or ``None`` for anomaly.
        train_size: Number of training rows.
        test_size:  Number of test rows.
        stratified: ``True`` if stratified split was actually applied.
        warnings:   Non-empty when stratification fell back to random.
    """

    X_train: pd.DataFrame
    X_test: pd.DataFrame
    y_train: pd.Series | None
    y_test: pd.Series | None
    train_size: int
    test_size: int
    stratified: bool
    warnings: list[str] = field(default_factory=list)


# ─── Splitter ────────────────────────────────────────────────────────────
def split_dataset(
    X: pd.DataFrame,
    y: pd.Series | None,
    task: str,
    test_ratio: float = DEFAULT_TEST_RATIO,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> SplitResult:
    """Split features and target into train/test sets.

    Args:
        X:            Feature DataFrame (target column must already be removed).
        y:            Target Series, or ``None`` for anomaly detection.
        task:         One of ``"classification"``, ``"regression"``, or
                      ``"anomaly"``.
        test_ratio:   Fraction of data for the test set (default ``0.2``).
        random_state: Random seed for reproducibility (default ``42``).

    Returns:
        A :class:`SplitResult` with train/test DataFrames and metadata.

    Notes:
        - Classification: stratify=y attempted; falls back to None + warning
          if sklearn raises ``ValueError`` (too few samples per class).
        - Anomaly: returns ``X_test = empty DataFrame``, ``y_train = y_test = None``.
    """
    # ── Anomaly: no split needed ─────────────────────────────────────────
    if task == TASK_ANOMALY:
        empty = pd.DataFrame(columns=X.columns)
        return SplitResult(
            X_train=X.reset_index(drop=True),
            X_test=empty,
            y_train=None,
            y_test=None,
            train_size=len(X),
            test_size=0,
            stratified=False,
        )

    # ── Classification: try stratified split ─────────────────────────────
    warnings: list[str] = []
    stratified = False

    if task == TASK_CLASSIFICATION and y is not None:
        try:
            X_train, X_test, y_train, y_test = train_test_split(
                X,
                y,
                test_size=test_ratio,
                random_state=random_state,
                stratify=y,
            )
            stratified = True
        except ValueError as exc:
            warnings.append(
                f"Stratified split failed ({exc}); falling back to random split. "
                "Check that every class has at least 2 samples."
            )
            X_train, X_test, y_train, y_test = train_test_split(
                X,
                y,
                test_size=test_ratio,
                random_state=random_state,
            )
    else:
        # Regression (or no target): plain random split
        if y is not None:
            X_train, X_test, y_train, y_test = train_test_split(
                X,
                y,
                test_size=test_ratio,
                random_state=random_state,
            )
        else:
            X_train, X_test = train_test_split(
                X,
                test_size=test_ratio,
                random_state=random_state,
            )
            y_train = y_test = None

    return SplitResult(
        X_train=X_train.reset_index(drop=True),
        X_test=X_test.reset_index(drop=True),
        y_train=y_train.reset_index(drop=True) if y_train is not None else None,
        y_test=y_test.reset_index(drop=True) if y_test is not None else None,
        train_size=len(X_train),
        test_size=len(X_test),
        stratified=stratified,
        warnings=warnings,
    )


__all__ = [
    "SplitResult",
    "split_dataset",
]
