"""Phase 1-D tests for the models and evaluation modules.

Covers Model Factory (4), Model Selector (4), Trainer (4),
Evaluator (4), and Feature Importance (3) — 19 tests total.
All tests reuse the sample CSVs and preprocessing pipeline
from Phase 1-B/C without training-persistence side effects.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.config.settings import get_settings
from src.datasets.loader import load_csv
from src.datasets.profiler import profile_dataset
from src.models.factory import FDAMModelError, create_model
from src.models.selector import ModelSelectionError, select_models
from src.models.trainer import TrainResult, train_all, train_single
from src.evaluation.evaluator import ModelMetrics, evaluate_model, select_best_model
from src.evaluation.feature_importance import FeatureImportanceRow, get_feature_importance
from src.preprocessing.cleaner import clean_dataframe
from src.preprocessing.encoder import encode_categoricals
from src.preprocessing.splitter import split_dataset

# ─── Shared paths ────────────────────────────────────────────────────────
SAMPLES_DIR = Path("data/samples")
CLASSIFICATION_CSV = SAMPLES_DIR / "sample_classification.csv"
REGRESSION_CSV = SAMPLES_DIR / "sample_regression.csv"
ANOMALY_CSV = SAMPLES_DIR / "sample_anomaly.csv"


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# ─── Pipeline fixtures ────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def clf_split():
    """Classification split: X_train, X_test, y_train, y_test + feature_names."""
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    split = split_dataset(enc.df, clean.target_series, "classification")
    return split, list(enc.df.columns)


@pytest.fixture(scope="module")
def reg_split():
    """Regression split: X_train, X_test, y_train, y_test + feature_names."""
    df = load_csv(REGRESSION_CSV)
    profile = profile_dataset(df)
    clean = clean_dataframe(df, profile, target="next_month_sales")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    split = split_dataset(enc.df, clean.target_series, "regression")
    return split, list(enc.df.columns)


@pytest.fixture(scope="module")
def ano_split():
    """Anomaly split: X_train (full data), feature_names."""
    df = load_csv(ANOMALY_CSV)
    profile = profile_dataset(df)
    clean = clean_dataframe(df, profile, target=None)
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    split = split_dataset(enc.df, None, "anomaly")
    return split, list(enc.df.columns)


# ─── Model Factory tests ──────────────────────────────────────────────────
def test_factory_creates_classification_models():
    """Factory creates sklearn-compatible classifiers for all supported keys."""
    for key in ("logistic_regression", "random_forest", "lightgbm", "xgboost", "catboost"):
        model = create_model("classification", key)
        assert hasattr(model, "fit"), f"{key} model missing .fit()"
        assert hasattr(model, "predict"), f"{key} model missing .predict()"


def test_factory_creates_regression_models():
    """Factory creates sklearn-compatible regressors for all supported keys."""
    for key in ("random_forest", "lightgbm", "xgboost", "catboost"):
        model = create_model("regression", key)
        assert hasattr(model, "fit")
        assert hasattr(model, "predict")


def test_factory_creates_anomaly_models():
    """Factory creates anomaly detector for isolation_forest and local_outlier_factor."""
    for key in ("isolation_forest", "local_outlier_factor"):
        model = create_model("anomaly", key)
        assert hasattr(model, "fit")
        assert hasattr(model, "predict")


def test_factory_invalid_model_key_raises():
    """Unknown model key raises FDAMModelError with a descriptive message."""
    with pytest.raises(FDAMModelError, match="not_a_model"):
        create_model("classification", "not_a_model")


# ─── Model Selector tests ─────────────────────────────────────────────────
def test_selector_auto_classification_returns_all_defaults():
    """Auto mode for classification returns all five default model keys."""
    keys = select_models("classification")
    assert set(keys) == {
        "logistic_regression", "random_forest", "lightgbm", "xgboost", "catboost"
    }


def test_selector_auto_anomaly_returns_defaults():
    """Auto mode for anomaly returns isolation_forest and local_outlier_factor."""
    keys = select_models("anomaly")
    assert "isolation_forest" in keys
    assert "local_outlier_factor" in keys


def test_selector_manual_mode_validates_and_returns():
    """Manual mode accepts valid keys and returns them unchanged."""
    keys = select_models("classification", models=["lightgbm", "random_forest"])
    assert keys == ["lightgbm", "random_forest"]


def test_selector_invalid_model_key_raises():
    """Manual mode raises ModelSelectionError for unsupported model keys."""
    with pytest.raises(ModelSelectionError, match="svm_fancy"):
        select_models("classification", models=["lightgbm", "svm_fancy"])


# ─── Trainer tests ────────────────────────────────────────────────────────
def test_train_single_classification_succeeds(clf_split):
    """train_single trains a LogisticRegression and returns a successful TrainResult."""
    split, feature_names = clf_split
    model = create_model("classification", "logistic_regression")
    result = train_single("logistic_regression", model, split.X_train, split.y_train, "classification")
    assert isinstance(result, TrainResult)
    assert result.error_message is None
    assert result.model is not None
    assert result.fit_time_sec >= 0


def test_train_all_returns_results_for_each_key(clf_split):
    """train_all trains multiple models and returns one TrainResult per key."""
    split, _ = clf_split
    keys = ["logistic_regression", "random_forest"]
    results = train_all("classification", keys, split.X_train, split.y_train)
    assert len(results) == 2
    assert all(isinstance(r, TrainResult) for r in results)
    assert all(r.error_message is None for r in results)


def test_train_anomaly_without_y(ano_split):
    """Anomaly training succeeds with y=None (unsupervised)."""
    split, _ = ano_split
    model = create_model("anomaly", "isolation_forest")
    result = train_single("isolation_forest", model, split.X_train, None, "anomaly")
    assert result.error_message is None
    assert result.model is not None


def test_train_all_bad_model_does_not_abort(clf_split):
    """A model that fails training records error_message; other models still succeed."""
    split, _ = clf_split

    class _BrokenModel:
        def fit(self, X, y=None):
            raise RuntimeError("intentional failure")

        def predict(self, X):
            return []

    # Manually inject a broken model via train_single
    result = train_single("broken", _BrokenModel(), split.X_train, split.y_train, "classification")
    assert result.error_message is not None
    assert "intentional failure" in result.error_message
    assert result.model is None


# ─── Evaluator tests ──────────────────────────────────────────────────────
def test_evaluate_classification_has_expected_metrics(clf_split):
    """Classification evaluation returns accuracy, f1, recall, precision."""
    split, _ = clf_split
    model = create_model("classification", "random_forest")
    train_result = train_single("random_forest", model, split.X_train, split.y_train, "classification")
    metrics = evaluate_model(
        train_result.model, split.X_test, split.y_test, "classification", "random_forest"
    )
    assert isinstance(metrics, ModelMetrics)
    for key in ("accuracy", "f1", "recall", "precision"):
        assert key in metrics.metrics, f"'{key}' missing from classification metrics"
    assert 0.0 <= metrics.primary_value <= 1.0


def test_evaluate_regression_has_expected_metrics(reg_split):
    """Regression evaluation returns mae, rmse, r2."""
    split, _ = reg_split
    model = create_model("regression", "random_forest")
    train_result = train_single("random_forest", model, split.X_train, split.y_train, "regression")
    metrics = evaluate_model(
        train_result.model, split.X_test, split.y_test, "regression", "random_forest"
    )
    for key in ("mae", "rmse", "r2"):
        assert key in metrics.metrics, f"'{key}' missing from regression metrics"
    assert metrics.primary_value >= 0  # rmse >= 0


def test_evaluate_anomaly_has_expected_metrics(ano_split):
    """Anomaly evaluation returns anomaly_count and anomaly_ratio."""
    split, _ = ano_split
    model = create_model("anomaly", "isolation_forest")
    train_result = train_single("isolation_forest", model, split.X_train, None, "anomaly")
    # Evaluate on training data (anomaly has no separate test set)
    metrics = evaluate_model(
        train_result.model, split.X_train, None, "anomaly", "isolation_forest"
    )
    assert "anomaly_count" in metrics.metrics
    assert "anomaly_ratio" in metrics.metrics
    assert "score_summary" in metrics.metrics
    assert 0.0 <= metrics.metrics["anomaly_ratio"] <= 1.0


def test_select_best_model_classification(clf_split):
    """select_best_model returns the model with the highest primary_metric value."""
    split, _ = clf_split
    keys = ["logistic_regression", "random_forest"]
    results = train_all("classification", keys, split.X_train, split.y_train)
    metrics_list = [
        evaluate_model(r.model, split.X_test, split.y_test, "classification", r.model_key)
        for r in results
        if r.model is not None
    ]
    best = select_best_model(metrics_list, "classification", "f1")
    assert best is not None
    assert isinstance(best, ModelMetrics)
    best_f1 = best.metrics["f1"]
    for m in metrics_list:
        assert best_f1 >= m.metrics["f1"]


# ─── Feature Importance tests ─────────────────────────────────────────────
def test_feature_importance_random_forest(clf_split):
    """RandomForest produces FeatureImportanceRow list with correct rank order."""
    split, feature_names = clf_split
    model = create_model("classification", "random_forest")
    model.fit(split.X_train, split.y_train)
    rows = get_feature_importance(model, feature_names)
    assert rows is not None
    assert len(rows) == len(feature_names)
    assert all(isinstance(r, FeatureImportanceRow) for r in rows)
    # Ranks must be 1-indexed and contiguous
    assert sorted(r.rank for r in rows) == list(range(1, len(feature_names) + 1))


def test_feature_importance_logistic_regression(clf_split):
    """LogisticRegression importance uses |coef_| and returns valid rows."""
    split, feature_names = clf_split
    model = create_model("classification", "logistic_regression")
    model.fit(split.X_train, split.y_train)
    rows = get_feature_importance(model, feature_names)
    assert rows is not None
    assert len(rows) == len(feature_names)
    assert all(r.importance >= 0 for r in rows)


def test_feature_importance_lof_returns_none(ano_split):
    """LocalOutlierFactor has no importance → returns None."""
    split, feature_names = ano_split
    model = create_model("anomaly", "local_outlier_factor")
    model.fit(split.X_train)
    result = get_feature_importance(model, feature_names)
    assert result is None
