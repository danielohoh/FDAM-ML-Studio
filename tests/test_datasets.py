"""Phase 1-B tests for the datasets module.

Covers loader, profiler, validator, and registry — added incrementally
per TDD discipline (RED → GREEN per module).

Test counts by module:
  loader:    6 tests
  profiler:  4 tests
  validator: 6 tests
  registry:  4 tests
  total:    20 tests
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.config.settings import get_settings

# ─── Shared fixtures & paths ─────────────────────────────────────────────
SAMPLES_DIR = Path("data/samples")
CLASSIFICATION_CSV = SAMPLES_DIR / "sample_classification.csv"
REGRESSION_CSV = SAMPLES_DIR / "sample_regression.csv"
ANOMALY_CSV = SAMPLES_DIR / "sample_anomaly.csv"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Ensure each test sees a fresh Settings instance."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# ─── Loader tests ────────────────────────────────────────────────────────
from src.datasets.loader import (
    FDAMDatasetError,
    FDAMEmptyFileError,
    load_csv,
)


def test_load_csv_classification_sample():
    """Classification sample loads with the expected shape and columns."""
    df = load_csv(CLASSIFICATION_CSV)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 500
    assert "sales_drop_next_month" in df.columns
    assert "store_id" in df.columns


def test_load_csv_regression_sample():
    """Regression sample loads with the expected shape and target column."""
    df = load_csv(REGRESSION_CSV)
    assert len(df) == 400
    assert "next_month_sales" in df.columns
    assert "floor_area" in df.columns


def test_load_csv_anomaly_sample():
    """Anomaly sample loads with the expected ratio and label columns."""
    df = load_csv(ANOMALY_CSV)
    assert len(df) == 300
    assert "sales_per_purchase_ratio" in df.columns
    assert "label" in df.columns


def test_load_csv_invalid_extension(tmp_path):
    """A .txt file must raise FDAMDatasetError mentioning 'extension'."""
    bad = tmp_path / "bad.txt"
    bad.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(FDAMDatasetError, match="extension"):
        load_csv(bad)


def test_load_csv_nonexistent_file(tmp_path):
    """A missing path raises FileNotFoundError (or FDAMDatasetError)."""
    missing = tmp_path / "does_not_exist.csv"
    with pytest.raises((FileNotFoundError, FDAMDatasetError)):
        load_csv(missing)


def test_load_csv_empty_file(tmp_path):
    """A zero-byte CSV raises FDAMEmptyFileError."""
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    with pytest.raises(FDAMEmptyFileError):
        load_csv(empty)


# ─── Profiler tests ──────────────────────────────────────────────────────
from src.datasets.profiler import DatasetProfile, profile_dataset


def test_profile_returns_correct_row_column_count():
    """Row/column counts and column_names match the loaded DataFrame exactly."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    assert isinstance(profile, DatasetProfile)
    assert profile.row_count == 500
    assert profile.column_count == 10
    assert set(profile.column_names) == set(df.columns)


def test_profile_classifies_numeric_columns():
    """Continuous numeric columns are detected and have mean/min/max populated."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    for col in ("sales_30d", "sales_60d", "qscv_score", "delivery_ratio"):
        assert col in profile.numeric_columns, f"{col} expected in numeric_columns"
        assert profile.columns[col].col_type == "numeric"
        assert profile.columns[col].mean is not None


def test_profile_classifies_categorical_columns():
    """String/object columns without datetime signal are classified as categorical."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    for col in ("store_id", "region", "store_type"):
        assert col in profile.categorical_columns, f"{col} expected in categorical_columns"
        assert profile.columns[col].col_type == "categorical"
        assert profile.columns[col].top_categories is not None


def test_profile_missing_summary_only_nonzero():
    """missing_summary contains only columns with missing_ratio > 0."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    # target column was generated without NaN
    assert "sales_drop_next_month" not in profile.missing_summary
    # all reported ratios are strictly positive
    assert all(r > 0 for r in profile.missing_summary.values())


# ─── Validator tests ─────────────────────────────────────────────────────
from src.datasets.validator import ValidationResult, validate_dataset


def test_validate_classification_valid():
    """A well-formed classification dataset passes with no errors."""
    df = load_csv(CLASSIFICATION_CSV)
    result = validate_dataset(df, task="classification", target="sales_drop_next_month")
    assert isinstance(result, ValidationResult)
    assert result.is_valid is True
    assert result.errors == []


def test_validate_regression_valid():
    """A well-formed regression dataset passes with no errors."""
    df = load_csv(REGRESSION_CSV)
    result = validate_dataset(df, task="regression", target="next_month_sales")
    assert result.is_valid is True
    assert result.errors == []


def test_validate_anomaly_without_target():
    """anomaly task must succeed when target=None (unsupervised scenario)."""
    df = load_csv(ANOMALY_CSV)
    result = validate_dataset(df, task="anomaly", target=None)
    assert result.is_valid is True
    assert result.errors == []


def test_validate_missing_target_column():
    """classification with a non-existent target column yields is_valid=False."""
    df = load_csv(CLASSIFICATION_CSV)
    result = validate_dataset(df, task="classification", target="nonexistent_col")
    assert result.is_valid is False
    assert any("nonexistent_col" in e for e in result.errors)


def test_validate_unsupported_task():
    """An unsupported task string yields is_valid=False."""
    df = load_csv(CLASSIFICATION_CSV)
    result = validate_dataset(df, task="time_series", target="sales_drop_next_month")
    assert result.is_valid is False
    assert any("time_series" in e for e in result.errors)


def test_validate_too_few_rows_warning():
    """A DataFrame with fewer rows than MIN_ROWS_WARNING gets a warning, not an error."""
    df = load_csv(CLASSIFICATION_CSV).head(50)
    result = validate_dataset(df, task="classification", target="sales_drop_next_month")
    assert result.is_valid is True          # still valid — warning only
    assert any("rows" in w.lower() for w in result.warnings)
