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

from pathlib import Path

import pandas as pd
import pytest

from src.config.settings import get_settings
from src.datasets.loader import (
    FDAMDatasetError,
    FDAMEmptyFileError,
    load_csv,
)
from src.datasets.profiler import DatasetProfile, profile_dataset
from src.datasets.registry import DatasetRecord, list_datasets, register_dataset
from src.datasets.validator import ValidationResult, validate_dataset

# ─── Shared fixtures & paths ─────────────────────────────────────────────
SAMPLES_DIR = Path("data/samples")
CLASSIFICATION_CSV = SAMPLES_DIR / "sample_classification.csv"
REGRESSION_CSV = SAMPLES_DIR / "sample_regression.csv"
ANOMALY_CSV = SAMPLES_DIR / "sample_anomaly.csv"
PROCUREMENT_RISK_CSV = SAMPLES_DIR / "sample_procurement_risk.csv"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Ensure each test sees a fresh Settings instance."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# ─── Loader tests ────────────────────────────────────────────────────────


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


def test_load_csv_utf8_bom_file(tmp_path):
    """A UTF-8 BOM (utf-8-sig) CSV is parsed correctly, including Korean values.

    This covers the Excel-friendly encoding used by sample CSV fixtures.
    The BOM bytes (EF BB BF) must not bleed into column names or cell values.
    """
    bom_csv = tmp_path / "bom_test.csv"
    content = "store_id,region,store_type,value\nS0001,서울,직영,100\nS0002,부산,가맹,200\n"
    bom_csv.write_bytes(b"\xef\xbb\xbf" + content.encode("utf-8"))

    df = load_csv(bom_csv)

    assert list(df.columns) == ["store_id", "region", "store_type", "value"]
    assert len(df) == 2
    assert df["region"].tolist() == ["서울", "부산"]
    assert df["store_type"].tolist() == ["직영", "가맹"]


def test_sample_csvs_have_utf8_bom():
    """All three sample CSV fixtures are saved with UTF-8 BOM for Excel compatibility."""
    for csv_path in (CLASSIFICATION_CSV, REGRESSION_CSV, ANOMALY_CSV):
        bom = csv_path.read_bytes()[:3]
        assert bom == b"\xef\xbb\xbf", (
            f"{csv_path.name} is missing UTF-8 BOM. "
            "Run data/samples/generate_samples.py to regenerate."
        )


def test_sample_csvs_korean_region_values():
    """Sample CSVs contain the expected Korean region values."""
    expected_regions = {"서울", "인천", "부산", "대전", "광주"}
    for csv_path in (CLASSIFICATION_CSV, REGRESSION_CSV, ANOMALY_CSV):
        df = load_csv(csv_path)
        actual = set(df["region"].dropna().unique())
        assert actual == expected_regions, (
            f"{csv_path.name}: expected regions {expected_regions}, got {actual}"
        )


def test_sample_csvs_korean_store_type_values():
    """Sample CSVs contain the expected Korean store_type values."""
    expected_types = {"직영", "가맹", "특수"}
    for csv_path in (CLASSIFICATION_CSV, REGRESSION_CSV, ANOMALY_CSV):
        df = load_csv(csv_path)
        actual = set(df["store_type"].dropna().unique())
        assert actual == expected_types, (
            f"{csv_path.name}: expected store_types {expected_types}, got {actual}"
        )


# ─── Profiler tests ──────────────────────────────────────────────────────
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


# ─── Registry tests ──────────────────────────────────────────────────────
@pytest.fixture()
def isolated_registry(tmp_path, monkeypatch):
    """Redirect METADATA_DIR to a fresh temp directory for each test."""
    monkeypatch.setenv("METADATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    # Seed the empty registry file
    (tmp_path / "datasets.json").write_text("[]", encoding="utf-8")
    yield tmp_path
    get_settings.cache_clear()


def test_register_dataset_creates_record(isolated_registry):
    """register_dataset returns a DatasetRecord with the correct dataset_id format."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    record = register_dataset(CLASSIFICATION_CSV, "clf_test", profile)
    assert isinstance(record, DatasetRecord)
    assert record.dataset_name == "clf_test"
    assert record.row_count == 500
    assert record.column_count == 10
    assert len(record.file_hash) == 64      # SHA-256 hex


def test_dataset_id_format(isolated_registry):
    """dataset_id must match the pattern ds_YYYYMMDD_NNNN."""
    import re
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    record = register_dataset(CLASSIFICATION_CSV, "clf_test", profile)
    assert re.match(r"^ds_\d{8}_\d{4}$", record.dataset_id), (
        f"dataset_id '{record.dataset_id}' does not match ds_YYYYMMDD_NNNN"
    )


def test_register_same_file_twice_returns_same_record(isolated_registry):
    """Registering the same file twice (same hash) returns the original record."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    first = register_dataset(CLASSIFICATION_CSV, "clf_first", profile)
    second = register_dataset(CLASSIFICATION_CSV, "clf_second", profile)
    assert first.dataset_id == second.dataset_id
    assert first.file_hash == second.file_hash


def test_list_datasets_after_register(isolated_registry):
    """list_datasets returns exactly one entry after a single registration."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    register_dataset(CLASSIFICATION_CSV, "clf_test", profile)
    datasets = list_datasets()
    assert len(datasets) == 1
    assert datasets[0].dataset_name == "clf_test"


# ─── Phase 6-H: Procurement Risk sample tests ────────────────────────────


def test_load_csv_procurement_risk_sample():
    """Phase 6-H sample loads with the expected shape and all required columns."""
    df = load_csv(PROCUREMENT_RISK_CSV)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 500, f"Expected 500 rows, got {len(df)}"

    # Check all 21 required columns exist
    required_cols = [
        "company_id", "brand_id", "store_id", "base_month",
        "pos_sales_amount", "logistics_purchase_amount",
        "purchase_to_sales_ratio", "purchase_ratio_vs_brand_avg",
        "required_item_missing_count", "main_item_purchase_qty",
        "main_item_sales_ratio", "pos_sales_growth_rate",
        "purchase_growth_rate", "menu_sales_count",
        "expected_purchase_qty", "purchase_gap_rate",
        "qscv_score", "cs_count", "region", "store_type",
        "procurement_risk_label",
    ]
    for col in required_cols:
        assert col in df.columns, f"Missing column: {col}"


def test_procurement_risk_label_distribution():
    """Phase 6-H: label distribution is realistic (10-25% positive rate)."""
    df = load_csv(PROCUREMENT_RISK_CSV)
    pos_rate = df["procurement_risk_label"].mean()
    assert 0.10 <= pos_rate <= 0.25, (
        f"Positive rate {pos_rate:.1%} is outside expected 10-25% range. "
        "Check generate_samples.py risk population logic."
    )


def test_procurement_risk_bom_encoding():
    """Phase 6-H: sample_procurement_risk.csv uses UTF-8 BOM encoding."""
    bom = PROCUREMENT_RISK_CSV.read_bytes()[:3]
    assert bom == b"\xef\xbb\xbf", (
        "sample_procurement_risk.csv must use UTF-8 BOM (utf-8-sig) "
        "so Excel displays Korean text correctly."
    )


def test_procurement_risk_feature_ranges():
    """Phase 6-H: key numeric features are within expected business ranges."""
    df = load_csv(PROCUREMENT_RISK_CSV)

    # purchase_to_sales_ratio: should be between 0.05 and 0.70 for all stores
    ratio = df["purchase_to_sales_ratio"].dropna()
    assert ratio.min() >= 0.05, f"purchase_to_sales_ratio too low: {ratio.min()}"
    assert ratio.max() <= 0.70, f"purchase_to_sales_ratio too high: {ratio.max()}"

    # required_item_missing_count: 0-5 range
    missing = df["required_item_missing_count"].dropna()
    assert missing.min() >= 0
    assert missing.max() <= 5

    # purchase_gap_rate: should be within -1.0 to +1.0
    gap = df["purchase_gap_rate"].dropna()
    assert gap.min() >= -1.0
    assert gap.max() <= 1.0


def test_procurement_risk_risk_stores_lower_ratio():
    """Phase 6-H: risk stores (label=1) have significantly lower purchase ratios."""
    df = load_csv(PROCUREMENT_RISK_CSV)
    df_clean = df.dropna(subset=["purchase_to_sales_ratio"])
    risk = df_clean[df_clean["procurement_risk_label"] == 1]["purchase_to_sales_ratio"]
    normal = df_clean[df_clean["procurement_risk_label"] == 0]["purchase_to_sales_ratio"]
    assert risk.mean() < normal.mean(), (
        "Risk stores should have lower purchase_to_sales_ratio than normal stores. "
        "This signals off-channel procurement patterns."
    )


def test_procurement_risk_upload_via_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Phase 6-H: sample_procurement_risk.csv can be uploaded via the dataset API."""
    import io

    from fastapi.testclient import TestClient

    from src.api.main import create_app

    # Set up isolated environment (mirrors test_api_datasets.isolated_env)
    data_dir = tmp_path / "data"
    metadata_dir = tmp_path / "metadata"
    (data_dir / "uploads").mkdir(parents=True)
    metadata_dir.mkdir()
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    get_settings.cache_clear()

    test_client = TestClient(create_app())
    csv_bytes = PROCUREMENT_RISK_CSV.read_bytes()
    r = test_client.post(
        "/datasets/upload",
        files={"file": ("sample_procurement_risk.csv", io.BytesIO(csv_bytes), "text/csv")},
        data={
            "dataset_name": "procurement_risk_poc",
            "task": "classification",
            "target": "procurement_risk_label",
            "template_id": "procurement_risk_template",
        },
    )
    assert r.status_code == 201, f"Upload failed: {r.status_code} - {r.text[:200]}"
    body = r.json()
    assert body["success"] is True
    data = body["data"]
    assert data["dataset_name"] == "procurement_risk_poc"
    assert data["row_count"] == 500
    assert data.get("template_id") == "procurement_risk_template"
