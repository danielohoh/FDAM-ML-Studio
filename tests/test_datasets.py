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
