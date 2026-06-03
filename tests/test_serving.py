"""Phase 1-F tests for the serving module (Predictor, Batch Predictor, Prediction Logger).

Covers load_model_artifacts (2), predict_single (4), batch_predictor (2),
and prediction_logger (2) — 10 tests total.
Each test uses an isolated temp directory for MODEL_DIR and METADATA_DIR.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config.settings import get_settings
from src.datasets.loader import load_csv
from src.datasets.profiler import profile_dataset
from src.evaluation.evaluator import evaluate_model
from src.models.factory import create_model
from src.models.trainer import train_single
from src.preprocessing.cleaner import clean_dataframe
from src.preprocessing.encoder import encode_categoricals
from src.preprocessing.feature_schema import FeatureSchema
from src.preprocessing.splitter import split_dataset
from src.registry.model_registry import promote_to_production
from src.registry.model_saver import save_model
from src.serving.predictor import FDAMPredictionError, load_model_artifacts, predict_single
from src.serving.batch_predictor import BatchPredictResult, predict_batch
from src.serving.prediction_logger import log_prediction

# ─── Shared paths ────────────────────────────────────────────────────────
CLASSIFICATION_CSV = Path("data/samples/sample_classification.csv")


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def serving_env(tmp_path, monkeypatch):
    """Set up isolated env with a saved + promoted classification model."""
    meta_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    meta_dir.mkdir()
    model_dir.mkdir()
    monkeypatch.setenv("METADATA_DIR", str(meta_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    get_settings.cache_clear()

    (meta_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    (meta_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")

    # ── Train and save ──────────────────────────────────────────────────
    df = load_csv(CLASSIFICATION_CSV)
    profile = profile_dataset(df)
    clean = clean_dataframe(df, profile, target="sales_drop_next_month")
    enc = encode_categoricals(clean.df, clean.categorical_cols)
    split = split_dataset(enc.df, clean.target_series, "classification")
    feature_names = list(enc.df.columns)

    model = create_model("classification", "random_forest")
    result = train_single("random_forest", model, split.X_train, split.y_train, "classification")

    metrics = evaluate_model(
        result.model, split.X_test, split.y_test, "classification", "random_forest"
    )
    schema = FeatureSchema(
        numeric_features=clean.numeric_cols,
        categorical_features=clean.categorical_cols,
        excluded_features=clean.excluded_cols + clean.datetime_dropped,
        leakage_warnings=[],
    )
    record = save_model(
        model=result.model,
        model_name="clf_model",
        task="classification",
        algorithm="random_forest",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
        target_series=clean.target_series,
        feature_names=feature_names,
    )
    promote_to_production("clf_model", record.version)

    # One sample row (pre-encoded, all features present)
    sample_row = split.X_test.iloc[0].to_dict()
    get_settings.cache_clear()

    yield {
        "meta_dir": meta_dir,
        "model_dir": model_dir,
        "version": record.version,
        "sample_row": sample_row,
        "X_test": split.X_test,
        "feature_names": feature_names,
    }
    get_settings.cache_clear()


# ─── Model Loader tests ───────────────────────────────────────────────────
def test_load_production_model_auto_detects_version(serving_env):
    """load_model_artifacts without version finds the production model."""
    artifacts = load_model_artifacts("clf_model")
    assert artifacts.model_name == "clf_model"
    assert artifacts.version == serving_env["version"]
    assert artifacts.task == "classification"
    assert hasattr(artifacts.model, "predict")


def test_load_specific_version(serving_env):
    """load_model_artifacts with explicit version loads that exact version."""
    artifacts = load_model_artifacts("clf_model", version=serving_env["version"])
    assert artifacts.version == serving_env["version"]


# ─── predict_single tests ─────────────────────────────────────────────────
def test_predict_single_classification_returns_result(serving_env):
    """predict_single returns a PredictResult with prediction field."""
    from src.serving.predictor import PredictResult
    result = predict_single("clf_model", serving_env["sample_row"])
    assert isinstance(result, PredictResult)
    assert result.prediction in (0, 1)
    assert result.model_name == "clf_model"
    assert result.latency_ms >= 0


def test_predict_single_returns_probability(serving_env):
    """RandomForest supports predict_proba → probability is non-None."""
    result = predict_single("clf_model", serving_env["sample_row"])
    assert result.probability is not None
    assert 0.0 <= result.probability <= 1.0


def test_predict_single_threshold_override(serving_env):
    """Providing threshold=0.0 forces prediction=1; threshold=1.0 forces prediction=0."""
    result_low = predict_single("clf_model", serving_env["sample_row"], threshold=0.0)
    result_high = predict_single("clf_model", serving_env["sample_row"], threshold=1.0)
    assert result_low.prediction == 1
    assert result_high.prediction == 0


def test_predict_single_missing_feature_raises_error(serving_env):
    """Dropping a required feature raises FDAMPredictionError."""
    incomplete = dict(serving_env["sample_row"])  # copy
    first_feature = next(iter(incomplete))
    del incomplete[first_feature]
    with pytest.raises(FDAMPredictionError, match=first_feature):
        predict_single("clf_model", incomplete)


# ─── Batch Predictor tests ───────────────────────────────────────────────
def test_predict_batch_returns_dataframe_with_prediction_col(serving_env):
    """predict_batch returns BatchPredictResult with 'prediction' column added."""
    result = predict_batch("clf_model", serving_env["X_test"].head(10))
    assert isinstance(result, BatchPredictResult)
    assert result.n_rows == 10
    assert "prediction" in result.result_df.columns
    assert "prediction_probability" in result.result_df.columns
    assert len(result.result_df) == 10


def test_predict_batch_saves_csv_when_requested(serving_env):
    """save_output=True writes a CSV file to the outputs/predictions directory."""
    result = predict_batch(
        "clf_model",
        serving_env["X_test"].head(5),
        save_output=True,
        output_dir=serving_env["meta_dir"].parent / "outputs" / "predictions",
    )
    assert result.output_path is not None
    assert Path(result.output_path).exists()


# ─── Prediction Logger tests ─────────────────────────────────────────────
def test_prediction_log_is_saved_to_jsonl(serving_env):
    """log_prediction appends a line to prediction_logs.jsonl."""
    log_path = serving_env["meta_dir"] / "prediction_logs.jsonl"
    initial_lines = log_path.read_text(encoding="utf-8").strip()
    initial_count = len(initial_lines.splitlines()) if initial_lines else 0

    log_prediction(
        model_name="clf_model",
        version=serving_env["version"],
        input_data=serving_env["sample_row"],
        prediction=1,
        probability=0.75,
    )

    final_lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(final_lines) == initial_count + 1


def test_prediction_log_has_required_fields(serving_env):
    """Logged entry contains all required fields from the spec."""
    log_path = serving_env["meta_dir"] / "prediction_logs.jsonl"
    log_prediction(
        model_name="clf_model",
        version=serving_env["version"],
        input_data=serving_env["sample_row"],
        prediction=0,
        probability=0.25,
        latency_ms=12.5,
    )
    last_line = log_path.read_text(encoding="utf-8").strip().splitlines()[-1]
    entry = json.loads(last_line)
    for field in ("request_id", "model_name", "version", "input_hash",
                  "prediction", "predicted_at", "latency_ms", "caller"):
        assert field in entry, f"'{field}' missing from log entry"
    assert entry["model_name"] == "clf_model"
    assert entry["prediction"] == 0
