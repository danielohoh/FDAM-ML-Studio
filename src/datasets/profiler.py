"""Dataset profiler: per-column type classification and summary statistics.

The profiler is intentionally read-only; it does not mutate the input
DataFrame. Numeric, datetime, and categorical columns are inferred via
``pandas.api.types`` plus a string-datetime heuristic (>80% parse rate).

Verification:
    >>> from src.datasets.loader import load_csv
    >>> from src.datasets.profiler import profile_dataset
    >>> df = load_csv("data/samples/sample_classification.csv")
    >>> p = profile_dataset(df)
    >>> p.row_count, p.column_count
    (500, 10)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd

# ─── Constants ──────────────────────────────────────────────────────────
_DATETIME_PARSE_THRESHOLD = 0.80
_SAMPLE_VALUE_COUNT = 5
_TOP_CATEGORY_COUNT = 5


# ─── Helpers ────────────────────────────────────────────────────────────
def _to_python(value: Any) -> Any:
    """Convert numpy/pandas scalars to JSON-safe native Python types."""
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def _infer_col_type(series: pd.Series) -> str:
    """Classify a column as numeric, datetime, categorical, or unknown.

    Priority order:
      1. bool → categorical (bool is a numeric subtype in pandas; treat separately)
      2. numeric dtype → numeric
      3. datetime64 dtype → datetime
      4. object/string dtype → try datetime heuristic, else categorical
      5. anything else → unknown
    """
    if pd.api.types.is_bool_dtype(series):
        return "categorical"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
        non_null = series.dropna()
        if not non_null.empty:
            parsed = pd.to_datetime(non_null, errors="coerce", format="mixed")
            success_rate = float(parsed.notna().sum()) / float(len(non_null))
            if success_rate > _DATETIME_PARSE_THRESHOLD:
                return "datetime"
        return "categorical"
    return "unknown"


# ─── Data classes ────────────────────────────────────────────────────────
@dataclass
class ColumnProfile:
    """Per-column statistics produced by :func:`profile_dataset`."""

    name: str
    dtype: str                          # pandas dtype string, e.g. "float64"
    col_type: str                       # "numeric" | "categorical" | "datetime" | "unknown"
    missing_count: int
    missing_ratio: float
    unique_count: int
    sample_values: list[Any]            # up to _SAMPLE_VALUE_COUNT non-null values
    mean: float | None = None           # numeric only
    std: float | None = None            # numeric only; None when ≤1 non-null row
    min: float | None = None            # numeric only
    max: float | None = None            # numeric only
    top_categories: dict[str, int] | None = None  # categorical only


@dataclass
class DatasetProfile:
    """DataFrame-wide profile aggregating per-column statistics."""

    row_count: int
    column_count: int
    column_names: list[str]
    columns: dict[str, ColumnProfile]
    numeric_columns: list[str]
    categorical_columns: list[str]
    datetime_columns: list[str]
    missing_summary: dict[str, float]   # {col_name: ratio} for cols with ratio > 0
    schema_json: dict[str, str]         # {col_name: dtype_str}


# ─── Profiling ───────────────────────────────────────────────────────────
def _profile_column(name: str, series: pd.Series) -> ColumnProfile:
    col_type = _infer_col_type(series)
    total = len(series)
    missing_count = int(series.isna().sum())
    missing_ratio = round(float(missing_count / total), 6) if total else 0.0
    unique_count = int(series.nunique(dropna=True))
    sample_values = [
        _to_python(v) for v in series.dropna().head(_SAMPLE_VALUE_COUNT).tolist()
    ]

    profile = ColumnProfile(
        name=name,
        dtype=str(series.dtype),
        col_type=col_type,
        missing_count=missing_count,
        missing_ratio=missing_ratio,
        unique_count=unique_count,
        sample_values=sample_values,
    )

    if col_type == "numeric":
        clean = series.dropna()
        if not clean.empty:
            profile.mean = float(clean.mean())
            profile.std = float(clean.std()) if len(clean) > 1 else None
            profile.min = float(clean.min())
            profile.max = float(clean.max())

    elif col_type == "categorical":
        counts = series.value_counts(dropna=True).head(_TOP_CATEGORY_COUNT)
        profile.top_categories = {str(k): int(v) for k, v in counts.items()}

    return profile


def profile_dataset(df: pd.DataFrame) -> DatasetProfile:
    """Build a :class:`DatasetProfile` from a pandas DataFrame.

    Args:
        df: Source DataFrame (not mutated).

    Returns:
        A :class:`DatasetProfile` with per-column statistics and aggregates.
    """
    columns: dict[str, ColumnProfile] = {}
    numeric: list[str] = []
    categorical: list[str] = []
    datetime_cols: list[str] = []
    missing: dict[str, float] = {}
    schema: dict[str, str] = {}

    for col in df.columns:
        prof = _profile_column(col, df[col])
        columns[col] = prof
        schema[col] = prof.dtype

        if prof.col_type == "numeric":
            numeric.append(col)
        elif prof.col_type == "categorical":
            categorical.append(col)
        elif prof.col_type == "datetime":
            datetime_cols.append(col)

        if prof.missing_ratio > 0:
            missing[col] = prof.missing_ratio

    return DatasetProfile(
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        column_names=list(df.columns),
        columns=columns,
        numeric_columns=numeric,
        categorical_columns=categorical,
        datetime_columns=datetime_cols,
        missing_summary=missing,
        schema_json=schema,
    )


__all__ = [
    "ColumnProfile",
    "DatasetProfile",
    "profile_dataset",
]
