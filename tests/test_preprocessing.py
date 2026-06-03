"""Phase 1-C tests for the preprocessing module.

Covers cleaner, encoder, splitter, and leakage_checker — added incrementally
per TDD discipline (RED → GREEN per module).

Test counts by module:
  cleaner:         5 tests
  encoder:         4 tests
  splitter:        5 tests
  leakage_checker: 4 tests
  total:          18 tests
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config.settings import get_settings
from src.datasets.loader import load_csv
from src.datasets.profiler import DatasetProfile, profile_dataset
from src.preprocessing.cleaner import CleanConfig, CleanResult, clean_dataframe
from src.preprocessing.encoder import EncodeResult, encode_categoricals
from src.preprocessing.leakage_checker import LeakageCheckResult, check_leakage
from src.preprocessing.splitter import SplitResult, split_dataset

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


@pytest.fixture()
def clf_df_and_profile() -> tuple[pd.DataFrame, DatasetProfile]:
    """Load classification sample + compute profile."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    return df, profile


@pytest.fixture()
def reg_df_and_profile() -> tuple[pd.DataFrame, DatasetProfile]:
    """Load regression sample + compute profile."""
    df = load_csv(REGRESSION_CSV)
    profile = profile_dataset(df)
    return df, profile


@pytest.fixture()
def ano_df_and_profile() -> tuple[pd.DataFrame, DatasetProfile]:
    """Load anomaly sample + compute profile."""
    df = load_csv(ANOMALY_CSV)
    profile = profile_dataset(df)
    return df, profile


# ─── Cleaner tests ────────────────────────────────────────────────────────
def test_clean_target_excluded_from_features(clf_df_and_profile):
    """Target column must not appear in the returned feature DataFrame."""
    df, profile = clf_df_and_profile
    result = clean_dataframe(df, profile, target="sales_drop_next_month")
    assert isinstance(result, CleanResult)
    assert "sales_drop_next_month" not in result.df.columns
    assert result.target_series is not None
    assert result.target_series.name == "sales_drop_next_month"


def test_clean_numeric_missing_filled(clf_df_and_profile):
    """Numeric columns with NaN must have zero missing after clean."""
    df, profile = clf_df_and_profile
    result = clean_dataframe(df, profile, target="sales_drop_next_month")
    for col in result.numeric_cols:
        assert result.df[col].isna().sum() == 0, f"{col} still has NaN after cleaning"


def test_clean_categorical_missing_filled(clf_df_and_profile):
    """Categorical columns with NaN must be filled with UNKNOWN."""
    df, profile = clf_df_and_profile
    result = clean_dataframe(df, profile, target="sales_drop_next_month")
    for col in result.categorical_cols:
        assert result.df[col].isna().sum() == 0, f"{col} still has NaN after cleaning"


def test_clean_datetime_columns_dropped(clf_df_and_profile):
    """datetime columns are excluded from features when drop_datetime=True."""
    df, profile = clf_df_and_profile
    assert "base_date" in profile.datetime_columns
    result = clean_dataframe(df, profile, target="sales_drop_next_month")
    assert "base_date" not in result.df.columns
    assert "base_date" in result.datetime_dropped


def test_clean_prediction_mode_uses_fitted_imputer(clf_df_and_profile):
    """Predict mode: fitted imputers are reused, no re-fitting on new data."""
    df, profile = clf_df_and_profile
    # Fit on training data
    train_result = clean_dataframe(df, profile, target="sales_drop_next_month")
    # Simulate a new prediction batch (first 10 rows)
    predict_df = df.head(10).copy()
    pred_result = clean_dataframe(
        predict_df,
        profile,
        target=None,
        fitted_numeric_imputer=train_result.numeric_imputer,
        fitted_categorical_imputer=train_result.categorical_imputer,
    )
    # Must use the same imputer instances (identity check is fine — same object)
    assert pred_result.numeric_imputer is train_result.numeric_imputer
    assert pred_result.categorical_imputer is train_result.categorical_imputer
    # Features must be clean
    for col in pred_result.numeric_cols:
        assert pred_result.df[col].isna().sum() == 0


# ─── Encoder tests ────────────────────────────────────────────────────────
def test_encode_categoricals_ordinal_numeric_output(clf_df_and_profile):
    """After encoding, formerly-categorical columns must be numeric dtype."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    result = encode_categoricals(clean.df, clean.categorical_cols)
    assert isinstance(result, EncodeResult)
    for col in result.encoded_cols:
        assert pd.api.types.is_numeric_dtype(result.df[col]), (
            f"Column '{col}' is not numeric after encoding"
        )


def test_encode_unknown_category_no_error(clf_df_and_profile):
    """Unknown category values at prediction time must not raise an error."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    train_result = encode_categoricals(clean.df, clean.categorical_cols)
    # Create prediction data with unseen category
    pred_df = clean.df.head(5).copy()
    pred_df["region"] = "제주"  # Not in training data
    pred_result = encode_categoricals(
        pred_df, clean.categorical_cols, fitted_encoder=train_result.encoder
    )
    # Must not raise; unknown_value sentinel used instead
    assert pred_result.df["region"].isna().sum() == 0
    assert pd.api.types.is_numeric_dtype(pred_result.df["region"])


def test_encode_prediction_mode_uses_fitted_encoder(clf_df_and_profile):
    """Encoder passed at prediction time is reused, not re-fitted."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    train_result = encode_categoricals(clean.df, clean.categorical_cols)
    pred_df = clean.df.head(20).copy()
    pred_result = encode_categoricals(
        pred_df, clean.categorical_cols, fitted_encoder=train_result.encoder
    )
    assert pred_result.encoder is train_result.encoder


def test_encode_empty_categorical_cols_no_op(clf_df_and_profile):
    """No categorical columns → DataFrame is returned unchanged with None encoder."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    result = encode_categoricals(clean.df, [])
    assert result.encoder is None
    assert result.encoded_cols == []
    # Column values unchanged
    assert result.df.equals(clean.df)


# ─── Splitter tests ───────────────────────────────────────────────────────
def test_split_classification_correct_sizes(clf_df_and_profile):
    """test_ratio=0.2 on 500 rows → 400 train, 100 test."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    result = split_dataset(enc.df, clean.target_series, "classification")
    assert isinstance(result, SplitResult)
    assert result.train_size == 400
    assert result.test_size == 100
    assert result.X_train.shape[0] == 400
    assert result.X_test.shape[0] == 100


def test_split_classification_stratify_applied(clf_df_and_profile):
    """Classification split should attempt stratification."""
    df, profile = clf_df_and_profile
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    result = split_dataset(enc.df, clean.target_series, "classification")
    # stratified=True when stratification succeeded (no fallback warning)
    assert result.stratified is True
    assert result.y_train is not None
    assert result.y_test is not None


def test_split_regression_no_stratify(reg_df_and_profile):
    """Regression split must not use stratification."""
    df, profile = reg_df_and_profile
    clean = clean_dataframe(df, profile, target="next_month_sales")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    result = split_dataset(enc.df, clean.target_series, "regression")
    assert result.stratified is False
    assert result.train_size + result.test_size == len(df)


def test_split_anomaly_returns_full_train(ano_df_and_profile):
    """Anomaly task: entire dataset is X_train, X_test is empty."""
    df, profile = ano_df_and_profile
    clean = clean_dataframe(df, profile, target=None)
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    result = split_dataset(enc.df, None, "anomaly")
    assert result.X_train.shape[0] == enc.df.shape[0]
    assert result.X_test.shape[0] == 0
    assert result.y_train is None
    assert result.y_test is None


def test_split_stratify_fallback_warning():
    """When stratify fails (too-few samples per class), warn and fall back."""
    # Build a minimal df where one class has only 1 sample → stratify fails
    rng = np.random.default_rng(0)
    X = pd.DataFrame({"f1": rng.random(11), "f2": rng.random(11)})
    y = pd.Series([0] * 10 + [1], name="target")  # class 1 has only 1 sample
    result = split_dataset(X, y, "classification", test_ratio=0.2, random_state=42)
    # Must not raise; falls back to unstratified split
    assert result.stratified is False
    assert len(result.warnings) > 0
    assert result.train_size + result.test_size == 11


# ─── Leakage Checker tests ───────────────────────────────────────────────
def test_leakage_target_name_in_feature_col():
    """Column names that contain the target name are flagged as high_risk."""
    result = check_leakage(
        feature_cols=["sales_30d", "sales_drop_next_month_raw", "qscv_score"],
        target="sales_drop_next_month",
    )
    assert isinstance(result, LeakageCheckResult)
    assert "sales_drop_next_month_raw" in result.high_risk_cols
    assert result.has_warnings is True


def test_leakage_keyword_detection():
    """English leakage keywords trigger keyword_risk_cols."""
    result = check_leakage(
        feature_cols=["next_month_sales", "closed_date", "store_id"],
        target="churn_flag",
    )
    assert "next_month_sales" in result.keyword_risk_cols
    assert "closed_date" in result.keyword_risk_cols
    assert "store_id" not in result.keyword_risk_cols
    assert result.has_warnings is True


def test_leakage_korean_keyword_detection():
    """Korean leakage keywords trigger keyword_risk_cols."""
    result = check_leakage(
        feature_cols=["매출_30d", "폐점일자", "qscv_score"],
        target="위험_점수",
    )
    assert "폐점일자" in result.keyword_risk_cols
    assert "매출_30d" not in result.keyword_risk_cols


def test_leakage_clean_dataset_no_warnings():
    """A dataset with no leakage risk produces empty warnings."""
    result = check_leakage(
        feature_cols=["sales_30d", "qscv_score", "region", "store_type"],
        target="churn_flag",
    )
    assert result.has_warnings is False
    assert result.warnings == []
    assert result.high_risk_cols == []
    assert result.keyword_risk_cols == []
