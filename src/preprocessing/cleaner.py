"""Dataset cleaner: missing-value imputation and column-type separation.

The cleaner operates on a pre-profiled DataFrame, using
:class:`~src.datasets.profiler.DatasetProfile` to know which columns are
numeric, categorical, or datetime without re-scanning. Fitted imputers are
returned in :class:`CleanResult` so they can be reused at prediction time
without re-fitting on new data.

Verification:
    >>> from src.datasets.loader import load_csv
    >>> from src.datasets.profiler import profile_dataset
    >>> from src.preprocessing.cleaner import clean_dataframe
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> p = profile_dataset(df)
    >>> r = clean_dataframe(df, p, target="sales_drop_next_month")
    >>> r.df.shape, r.datetime_dropped
    ((500, 8), ['base_date'])
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
from sklearn.impute import SimpleImputer

from src.config.constants import CATEGORICAL_FILL_VALUE, NUMERIC_FILL_STRATEGY
from src.datasets.profiler import DatasetProfile


# ─── Config ──────────────────────────────────────────────────────────────
@dataclass
class CleanConfig:
    """Configuration for :func:`clean_dataframe`.

    Attributes:
        numeric_strategy:       SimpleImputer strategy for numeric columns.
                                One of ``"median"`` or ``"mean"``.
        categorical_fill_value: Constant fill value for categorical NaNs.
        drop_datetime:          When ``True`` (default), datetime columns are
                                excluded from the returned feature DataFrame.
    """

    numeric_strategy: str = NUMERIC_FILL_STRATEGY
    categorical_fill_value: str = CATEGORICAL_FILL_VALUE
    drop_datetime: bool = True


# ─── Result ──────────────────────────────────────────────────────────────
@dataclass
class CleanResult:
    """Output of :func:`clean_dataframe`.

    Attributes:
        df:                     Feature DataFrame (target + excluded + datetime removed).
        target_series:          Target column as a Series, or ``None`` when target
                                was not supplied.
        numeric_cols:           Numeric feature columns after imputation.
        categorical_cols:       Categorical feature columns after imputation.
        datetime_dropped:       Datetime columns removed from features.
        excluded_cols:          All explicitly excluded + target column names.
        numeric_imputer:        Fitted :class:`~sklearn.impute.SimpleImputer` for
                                numeric columns; reuse at prediction time.
        categorical_imputer:    Fitted :class:`~sklearn.impute.SimpleImputer` for
                                categorical columns; reuse at prediction time.
    """

    df: pd.DataFrame
    target_series: pd.Series | None
    numeric_cols: list[str] = field(default_factory=list)
    categorical_cols: list[str] = field(default_factory=list)
    datetime_dropped: list[str] = field(default_factory=list)
    excluded_cols: list[str] = field(default_factory=list)
    numeric_imputer: SimpleImputer | None = None
    categorical_imputer: SimpleImputer | None = None


# ─── Cleaner ─────────────────────────────────────────────────────────────
def clean_dataframe(
    df: pd.DataFrame,
    profile: DatasetProfile,
    target: str | None = None,
    exclude_cols: list[str] | None = None,
    config: CleanConfig | None = None,
    *,
    fitted_numeric_imputer: SimpleImputer | None = None,
    fitted_categorical_imputer: SimpleImputer | None = None,
) -> CleanResult:
    """Impute missing values and separate features from target/excluded columns.

    Args:
        df:                         Source DataFrame (not mutated).
        profile:                    Pre-computed :class:`DatasetProfile`.
        target:                     Target column name; excluded from features
                                    and returned as ``result.target_series``.
        exclude_cols:               Additional columns to exclude from features.
        config:                     Imputation configuration.  Defaults to
                                    ``CleanConfig()`` (median + UNKNOWN).
        fitted_numeric_imputer:     If provided, used as-is (prediction mode).
        fitted_categorical_imputer: If provided, used as-is (prediction mode).

    Returns:
        A :class:`CleanResult` with the imputed feature DataFrame, extracted
        target series, and the fitted imputers for reuse.
    """
    cfg = config or CleanConfig()
    excl: set[str] = set(exclude_cols or [])
    if target is not None:
        excl.add(target)

    # ── Extract target series ────────────────────────────────────────────
    target_series: pd.Series | None = None
    if target is not None and target in df.columns:
        target_series = df[target].copy()
        target_series.name = target

    # ── Determine feature column sets ───────────────────────────────────
    num_cols = [c for c in profile.numeric_columns if c not in excl]
    cat_cols = [c for c in profile.categorical_columns if c not in excl]
    dt_cols = [c for c in profile.datetime_columns if c not in excl]

    # ── Build working copy (exclude target + user-excluded + datetime) ──
    drop_cols = excl | (set(dt_cols) if cfg.drop_datetime else set())
    work = df.drop(columns=[c for c in drop_cols if c in df.columns]).copy()
    datetime_dropped = [c for c in dt_cols if cfg.drop_datetime and c in df.columns]

    # ── Numeric imputation ───────────────────────────────────────────────
    if fitted_numeric_imputer is not None:
        # Prediction mode: use the columns the imputer was fitted on
        num_imp = fitted_numeric_imputer
        fitted_num_cols = (
            list(num_imp.feature_names_in_)
            if hasattr(num_imp, "feature_names_in_")
            else num_cols
        )
        actual_num = [c for c in fitted_num_cols if c in work.columns]
        if actual_num:
            work[actual_num] = num_imp.transform(work[actual_num])
    elif num_cols:
        actual_num = [c for c in num_cols if c in work.columns]
        if actual_num:
            num_imp = SimpleImputer(strategy=cfg.numeric_strategy)
            work[actual_num] = num_imp.fit_transform(work[actual_num])
        else:
            num_imp = None
    else:
        num_imp = None
        actual_num = []

    # ── Categorical imputation ───────────────────────────────────────────
    if fitted_categorical_imputer is not None:
        # Prediction mode: use the columns the imputer was fitted on
        cat_imp = fitted_categorical_imputer
        fitted_cat_cols = (
            list(cat_imp.feature_names_in_)
            if hasattr(cat_imp, "feature_names_in_")
            else cat_cols
        )
        actual_cat = [c for c in fitted_cat_cols if c in work.columns]
        if actual_cat:
            work[actual_cat] = work[actual_cat].astype(object)
            work[actual_cat] = cat_imp.transform(work[actual_cat])
    elif cat_cols:
        actual_cat = [c for c in cat_cols if c in work.columns]
        if actual_cat:
            # Ensure object dtype before imputing (avoids dtype inference issues)
            work[actual_cat] = work[actual_cat].astype(object)
            cat_imp = SimpleImputer(
                strategy="constant", fill_value=cfg.categorical_fill_value
            )
            work[actual_cat] = cat_imp.fit_transform(work[actual_cat])
        else:
            cat_imp = None
    else:
        cat_imp = None
        actual_cat = []

    return CleanResult(
        df=work,
        target_series=target_series,
        numeric_cols=[c for c in num_cols if c in work.columns],
        categorical_cols=[c for c in cat_cols if c in work.columns],
        datetime_dropped=datetime_dropped,
        excluded_cols=sorted(excl),
        numeric_imputer=num_imp,
        categorical_imputer=cat_imp,
    )


__all__ = [
    "CleanConfig",
    "CleanResult",
    "clean_dataframe",
]
