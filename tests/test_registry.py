"""Phase 1-E tests for the model registry, versioning, and model saver.

Covers versioning (2), model_saver (7), model_registry CRUD (2),
promote/archive (2) — 13 tests total.
All tests use an isolated temp directory for MODEL_DIR and METADATA_DIR.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

from src.config.constants import STATUS_EXPERIMENT, STATUS_PRODUCTION, STATUS_STAGING
from src.config.settings import get_settings
from src.evaluation.evaluator import evaluate_model
from src.models.factory import create_model
from src.models.trainer import train_single
from src.preprocessing.feature_schema import FeatureSchema
from src.registry.model_registry import (
    ModelRecord,
    archive_model,
    get_model,
    list_model_versions,
    promote_to_production,
)
from src.registry.model_saver import save_model
from src.registry.versioning import get_next_version


# ─── Shared fixtures ─────────────────────────────────────────────────────
@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def isolated_model_env(tmp_path, monkeypatch):
    """Redirect MODEL_DIR and METADATA_DIR to fresh temp directories."""
    meta_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    meta_dir.mkdir()
    model_dir.mkdir()
    monkeypatch.setenv("METADATA_DIR", str(meta_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    get_settings.cache_clear()
    (meta_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture(scope="module")
def tiny_clf_artifacts():
    """Tiny 50-row classification model, metrics, and feature schema for tests."""
    rng = np.random.default_rng(42)
    X = pd.DataFrame({"f1": rng.random(50), "f2": rng.random(50)})
    # Interleave classes so both appear in train AND test splits
    y = pd.Series([0 if i % 5 != 0 else 1 for i in range(50)], name="target")
    X_train, X_test = X[:40].copy(), X[40:].copy()
    y_train, y_test = y[:40].copy(), y[40:].copy()

    model = create_model("classification", "logistic_regression")
    result = train_single("logistic_regression", model, X_train, y_train, "classification")
    metrics = evaluate_model(
        result.model, X_test, y_test, "classification", "logistic_regression"
    )
    schema = FeatureSchema(
        numeric_features=["f1", "f2"],
        categorical_features=[],
        excluded_features=["target"],
        leakage_warnings=[],
    )
    return result.model, metrics, schema, X_train, y_train, list(X.columns)


# ─── Versioning tests ────────────────────────────────────────────────────
def test_get_next_version_first_model_returns_v1():
    """When no prior versions exist, get_next_version returns 'v1'."""
    version = get_next_version("my_model", existing_records=[])
    assert version == "v1"


def test_get_next_version_increments_correctly():
    """v1 already exists → next version is v2."""
    existing = [
        {"model_name": "my_model", "version": "v1"},
        {"model_name": "other_model", "version": "v5"},  # different model — ignored
    ]
    version = get_next_version("my_model", existing_records=existing)
    assert version == "v2"


# ─── Model Saver tests ───────────────────────────────────────────────────
def test_save_model_creates_versioned_directory(isolated_model_env, tiny_clf_artifacts):
    """save_model creates models/{model_name}/{version}/ directory."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    assert isinstance(record, ModelRecord)
    assert record.version == "v1"
    model_path = Path(record.model_dir)
    assert model_path.is_dir()


def test_save_model_creates_model_joblib(isolated_model_env, tiny_clf_artifacts):
    """model.joblib is written and loadable via joblib.load."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    joblib_path = Path(record.model_dir) / "model.joblib"
    assert joblib_path.exists()
    loaded = joblib.load(joblib_path)
    assert hasattr(loaded, "predict")


def test_save_model_creates_metrics_json(isolated_model_env, tiny_clf_artifacts):
    """metrics.json is written and contains the expected metric keys."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    metrics_path = Path(record.model_dir) / "metrics.json"
    assert metrics_path.exists()
    content = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert "f1" in content
    assert "accuracy" in content


def test_save_model_creates_features_json(isolated_model_env, tiny_clf_artifacts):
    """features.json is written and contains numeric_features and categorical_features."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    features_path = Path(record.model_dir) / "features.json"
    assert features_path.exists()
    content = json.loads(features_path.read_text(encoding="utf-8"))
    assert "numeric_features" in content
    assert content["numeric_features"] == ["f1", "f2"]


def test_save_model_creates_config_json(isolated_model_env, tiny_clf_artifacts):
    """config.json contains required fields: model_name, version, task, algorithm."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    config_path = Path(record.model_dir) / "config.json"
    assert config_path.exists()
    content = json.loads(config_path.read_text(encoding="utf-8"))
    for key in ("model_name", "version", "task", "algorithm", "primary_metric", "created_at"):
        assert key in content, f"'{key}' missing from config.json"
    assert content["model_name"] == "clf_test"
    assert content["version"] == "v1"


def test_save_model_registers_in_registry(isolated_model_env, tiny_clf_artifacts):
    """After save_model, the record appears in model_registry.json."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
    )
    record = get_model("clf_test", "v1")
    assert record is not None
    assert record.model_name == "clf_test"
    assert record.version == "v1"
    assert record.status == STATUS_EXPERIMENT


def test_save_model_creates_label_info_for_classification(
    isolated_model_env, tiny_clf_artifacts
):
    """label_info.json is written for classification and contains classes list."""
    model, metrics, schema, _, y_train, _ = tiny_clf_artifacts
    record = save_model(
        model=model,
        model_name="clf_test",
        task="classification",
        algorithm="logistic_regression",
        metrics=metrics,
        feature_schema=schema,
        primary_metric="f1",
        target_series=y_train,
    )
    label_path = Path(record.model_dir) / "label_info.json"
    assert label_path.exists()
    content = json.loads(label_path.read_text(encoding="utf-8"))
    assert "classes" in content
    assert "class_distribution" in content
    assert set(content["classes"]) == {0, 1}


# ─── Model Registry CRUD tests ───────────────────────────────────────────
def test_list_model_versions_returns_all_saved(isolated_model_env, tiny_clf_artifacts):
    """After two save_model calls, list_model_versions returns both records."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    versions = list_model_versions("clf_test")
    assert len(versions) == 2
    assert {v.version for v in versions} == {"v1", "v2"}


# ─── Promote / Archive tests ─────────────────────────────────────────────
def test_promote_to_production_changes_status(isolated_model_env, tiny_clf_artifacts):
    """promote_to_production sets status to 'production'."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    promote_to_production("clf_test", "v1")
    record = get_model("clf_test", "v1")
    assert record is not None
    assert record.status == STATUS_PRODUCTION


def test_only_one_production_per_model_name(isolated_model_env, tiny_clf_artifacts):
    """Promoting v2 to production automatically demotes v1 to 'staging'."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    promote_to_production("clf_test", "v1")
    promote_to_production("clf_test", "v2")
    v1 = get_model("clf_test", "v1")
    v2 = get_model("clf_test", "v2")
    assert v2.status == STATUS_PRODUCTION
    assert v1.status == STATUS_STAGING


def test_archive_model_changes_status(isolated_model_env, tiny_clf_artifacts):
    """archive_model sets status to 'archived'."""
    model, metrics, schema, _, _, _ = tiny_clf_artifacts
    save_model(model=model, model_name="clf_test", task="classification",
               algorithm="logistic_regression", metrics=metrics,
               feature_schema=schema, primary_metric="f1")
    archive_model("clf_test", "v1")
    record = get_model("clf_test", "v1")
    assert record is not None
    assert record.status == "archived"
