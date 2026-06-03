"""Dataset validator: task-aware structural and quality checks.

Validates a pandas DataFrame against the target column and task type
before training begins. Returns a :class:`ValidationResult` that
distinguishes blocking *errors* from non-blocking *warnings*.

Verification:
    >>> from src.datasets.loader import load_csv
    >>> from src.datasets.validator import validate_dataset
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> r = validate_dataset(df, task="classification", target="sales_drop_next_month")
    >>> r.is_valid, r.errors
    (True, [])
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from src.config.constants import (
    IMBALANCE_WARNING_THRESHOLD,
    MIN_ROWS_WARNING,
    SUPPORTED_TASKS,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
)


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class ValidationResult:
    """Outcome of :func:`validate_dataset`.

    ``is_valid`` is ``True`` iff ``errors`` is empty. ``warnings`` do not
    prevent training but are surfaced to the user.
    """

    is_valid: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


# ─── Validator ───────────────────────────────────────────────────────────
def validate_dataset(
    df: pd.DataFrame,
    task: str,
    target: str | None = None,
    exclude_cols: list[str] | None = None,
) -> ValidationResult:
    """Validate a DataFrame against the requested task and target column.

    Args:
        df: Loaded DataFrame to validate.
        task: One of ``SUPPORTED_TASKS`` (classification, regression, anomaly).
        target: Name of the target column. May be ``None`` for anomaly tasks.
        exclude_cols: Columns the user wants to exclude from features.

    Returns:
        A :class:`ValidationResult` with ``is_valid``, ``errors``, and
        ``warnings`` populated.

    Validation rules (all blocking unless noted):
        1. ``task`` must be in ``SUPPORTED_TASKS``.
        2. Non-anomaly tasks require a non-None ``target``.
        3. ``target`` must exist as a column in ``df``.
        4. ``target`` column must have zero missing values.
        5. At least one feature column must remain after removing
           ``target`` and ``exclude_cols``.
        6. *(warning)* Columns where all values are missing.
        7. *(warning)* ``len(df) < MIN_ROWS_WARNING``.
        8. classification only: ``target`` must have ≥2 unique values.
        9. classification only: *(warning)* any class below
           ``IMBALANCE_WARNING_THRESHOLD``.
    """
    errors: list[str] = []
    warnings: list[str] = []
    excl = set(exclude_cols or [])

    # ── Rule 1: supported task ──────────────────────────────────────────
    if task not in SUPPORTED_TASKS:
        errors.append(
            f"Unsupported task '{task}'. Supported tasks: {SUPPORTED_TASKS}."
        )
        return ValidationResult(is_valid=False, errors=errors, warnings=warnings)

    # ── Rule 2: target required for non-anomaly ─────────────────────────
    if task != TASK_ANOMALY and target is None:
        errors.append(
            f"Task '{task}' requires a target column but target=None was given."
        )

    # ── Rule 3: target column existence ────────────────────────────────
    target_missing_from_df = target is not None and target not in df.columns
    if target_missing_from_df:
        available = ", ".join(df.columns.tolist())
        errors.append(
            f"Target column '{target}' not found in dataset. "
            f"Available columns: {available}."
        )

    # ── Rule 4: target column must be complete (no NaN) ────────────────
    if target is not None and not target_missing_from_df:
        n_missing = int(df[target].isna().sum())
        if n_missing > 0:
            errors.append(
                f"Target column '{target}' has {n_missing} missing value(s). "
                "Fill or drop missing targets before training."
            )

    # ── Rule 5: at least one feature column ────────────────────────────
    drop_from_features = excl | ({target} if target else set())
    feature_cols = [c for c in df.columns if c not in drop_from_features]
    if not feature_cols:
        errors.append(
            "No feature columns remain after removing the target and excluded columns. "
            "At least one feature column is required."
        )

    # ── Rule 6 (warning): all-missing columns ──────────────────────────
    for col in df.columns:
        if df[col].isna().all():
            warnings.append(
                f"Column '{col}' has all values missing and will be uninformative."
            )

    # ── Rule 7 (warning): insufficient rows ────────────────────────────
    if len(df) < MIN_ROWS_WARNING:
        warnings.append(
            f"Dataset has only {len(df)} rows, which is below the recommended "
            f"minimum of {MIN_ROWS_WARNING}. Model quality may be poor."
        )

    # ── Classification-only rules ───────────────────────────────────────
    if task == TASK_CLASSIFICATION and target is not None and not target_missing_from_df:
        unique_classes = df[target].dropna().unique()
        n_classes = len(unique_classes)

        # Rule 8: must have ≥2 classes
        if n_classes < 2:
            errors.append(
                f"Target column '{target}' has only {n_classes} unique value(s). "
                "Classification requires at least 2 distinct classes."
            )
        else:
            # Rule 9 (warning): class imbalance
            total = df[target].dropna().shape[0]
            value_counts = df[target].value_counts(normalize=True)
            imbalanced = [
                cls
                for cls, ratio in value_counts.items()
                if ratio < IMBALANCE_WARNING_THRESHOLD
            ]
            if imbalanced:
                warnings.append(
                    f"Target column '{target}' is imbalanced. Classes below "
                    f"{IMBALANCE_WARNING_THRESHOLD:.0%}: {imbalanced}. "
                    "Accuracy may be misleading — consider recall, f1, or pr_auc."
                )

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


__all__ = [
    "ValidationResult",
    "validate_dataset",
]
