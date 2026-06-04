# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 2-B-4 tests for the Prediction API endpoints.

Test strategy mirrors test_api_models.py + test_api_training.py:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- ``isolated_env`` redirects DATA_DIR + METADATA_DIR + MODEL_DIR + OUTPUT_DIR.
- ``predict_env`` extends isolated_env by training a tiny LogisticRegression
  and registering it as production. This avoids the slow full-training pipeline
  while still exercising the real predict_single / predict_batch code paths.
- All tests use the synchronous ``fastapi.testclient.TestClient``.
"""
from __future__ import annotations

import io
import json
from pathlib import Path

import joblib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sklearn.linear_model import LogisticRegression

from src.api.main import create_app
from src.config.settings import get_settings

# ── Sample data ───────────────────────────────────────────────────────────────

VALID_INPUT: dict = {"age": 25.0, "income": 50000.0, "score": 75.0}

SAMPLE_BATCH_CSV = (
    b"age,income,score\n"
    b"25.0,50000.0,75.0\n"
    b"30.0,60000.0,80.0\n"
    b"35.0,70000.0,85.0\n"
)

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Force a fresh Settings instance for every test."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect DATA_DIR, METADATA_DIR, MODEL_DIR, OUTPUT_DIR to tmp_path."""
    data_dir = tmp_path / "data"
    metadata_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    output_dir = tmp_path / "outputs"
    (data_dir / "uploads").mkdir(parents=True)
    metadata_dir.mkdir()
    model_dir.mkdir()
    (output_dir / "predictions").mkdir(parents=True)
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "training_jobs.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("OUTPUT_DIR", str(output_dir))
    get_settings.cache_clear()
    return tmp_path


def _train_and_register_tiny_model(env_path: Path) -> str:
    """Train a 20-row LogisticRegression, save artifacts, register as production.

    Returns the model_name. Version is always 'v1'.
    Features: age (numeric), income (numeric), score (numeric).
    Labels: alternating 0/1 over 20 rows.
    """
    model_name = "test_predict_clf"
    version = "v1"

    # 20 rows, 3 features, perfectly alternating labels
    X = np.array([[float(i), float(i * 1000), float(i * 3)] for i in range(1, 21)])
    y = np.array([0, 1] * 10)
    clf = LogisticRegression(random_state=42, max_iter=500)
    clf.fit(X, y)

    model_dir = env_path / "models" / model_name / version
    model_dir.mkdir(parents=True)
    joblib.dump(clf, model_dir / "model.joblib")

    (model_dir / "config.json").write_text(json.dumps({
        "model_name": model_name,
        "version": version,
        "task": "classification",
        "algorithm": "logistic_regression",
        "primary_metric": "f1",
        "threshold": 0.5,
        "random_state": 42,
        "created_at": "2026-06-01T10:00:00+09:00",
    }), encoding="utf-8")

    (model_dir / "features.json").write_text(json.dumps({
        "numeric_features": ["age", "income", "score"],
        "categorical_features": [],
        "excluded_features": [],
        "leakage_warnings": [],
        "total_feature_count": 3,
        "feature_names": ["age", "income", "score"],
    }), encoding="utf-8")

    (model_dir / "label_info.json").write_text(json.dumps({
        "target": "label",
        "classes": ["0", "1"],
        "class_distribution": {"0": 10, "1": 10},
    }), encoding="utf-8")

    record = {
        "model_name": model_name,
        "version": version,
        "task": "classification",
        "algorithm": "logistic_regression",
        "status": "production",
        "model_dir": str(model_dir),
        "primary_metric": "f1",
        "primary_value": 0.9,
        "created_at": "2026-06-01T10:00:00+09:00",
        "metrics": {"f1": 0.9, "precision": 0.9, "recall": 0.9},
        "feature_schema": {
            "numeric_features": ["age", "income", "score"],
            "categorical_features": [],
            "excluded_features": [],
            "leakage_warnings": [],
            "total_feature_count": 3,
        },
    }
    (env_path / "metadata" / "model_registry.json").write_text(
        json.dumps([record]), encoding="utf-8"
    )
    return model_name


@pytest.fixture
def predict_env(isolated_env: Path) -> tuple[Path, str]:
    """isolated_env plus a real tiny LogisticRegression promoted to production."""
    model_name = _train_and_register_tiny_model(isolated_env)
    return isolated_env, model_name


@pytest.fixture
def predict_client(predict_env: tuple[Path, str]) -> tuple[TestClient, str]:
    """TestClient backed by predict_env; returns (client, model_name) tuple."""
    _env_path, model_name = predict_env
    return TestClient(create_app()), model_name


@pytest.fixture
def client_auth_enabled(
    isolated_env: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    """TestClient with ENABLE_API_AUTH=true and a fixed test key."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    return TestClient(create_app())


# ── POST /predict/{model_name} — single-record ───────────────────────────────


def test_predict_single_success(predict_client: tuple[TestClient, str]) -> None:
    """Happy path: JSON body → 200 with all expected response fields."""
    client, model_name = predict_client
    r = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["success"] is True
    data = body["data"]
    assert data["model_name"] == model_name
    assert data["version"] == "v1"
    assert data["task"] == "classification"
    assert data["prediction"] in (0, 1)
    assert data["latency_ms"] >= 0
    assert isinstance(data["warnings"], list)
    assert "probability" in data
    assert "prediction_label" in data


def test_predict_uses_production_by_default(predict_client: tuple[TestClient, str]) -> None:
    """Omitting 'version' resolves to the production version (v1 in fixture)."""
    client, model_name = predict_client
    r = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT},
    )
    assert r.status_code == 200
    assert r.json()["data"]["version"] == "v1"


def test_predict_explicit_version(predict_client: tuple[TestClient, str]) -> None:
    """Passing version='v1' explicitly returns the same result as auto-resolve."""
    client, model_name = predict_client
    r = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT, "version": "v1"},
    )
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["version"] == "v1"
    assert data["prediction"] in (0, 1)


def test_predict_threshold_override(predict_client: tuple[TestClient, str]) -> None:
    """threshold=0.0 forces prediction=1; threshold=1.0 forces prediction=0."""
    client, model_name = predict_client

    # threshold=0.0 → int(probability >= 0.0) = int(True) = 1
    r_low = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT, "threshold": 0.0},
    )
    assert r_low.status_code == 200
    data_low = r_low.json()["data"]
    assert data_low["prediction"] == 1
    assert data_low["threshold"] == 0.0

    # threshold=1.0 → int(probability >= 1.0) = int(False) = 0
    r_high = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT, "threshold": 1.0},
    )
    assert r_high.status_code == 200
    data_high = r_high.json()["data"]
    assert data_high["prediction"] == 0
    assert data_high["threshold"] == 1.0


def test_predict_model_not_found(predict_client: tuple[TestClient, str]) -> None:
    """Unknown model_name → 404."""
    client, _ = predict_client
    r = client.post(
        "/predict/ghost_model_xyz",
        json={"input_data": VALID_INPUT, "target": "label"},
    )
    assert r.status_code == 404
    body = r.json()
    assert body["success"] is False
    assert "ghost_model_xyz" in body["message"]


def test_predict_missing_features(predict_client: tuple[TestClient, str]) -> None:
    """Sending only partial features → 422 Unprocessable Entity."""
    client, model_name = predict_client
    r = client.post(
        f"/predict/{model_name}",
        json={"input_data": {"age": 25.0}},  # missing: income, score
    )
    assert r.status_code == 422
    body = r.json()
    assert body["success"] is False
    assert "missing required features" in body["message"].lower()


# ── POST /predict/{model_name}/batch ─────────────────────────────────────────


def test_batch_predict_success(predict_client: tuple[TestClient, str]) -> None:
    """Upload 3-row CSV → 200, n_rows=3, preview has 3 rows with prediction column."""
    client, model_name = predict_client
    r = client.post(
        f"/predict/{model_name}/batch",
        files={"file": ("batch.csv", io.BytesIO(SAMPLE_BATCH_CSV), "text/csv")},
        data={"save_output": "false", "log": "false"},
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    assert data["model_name"] == model_name
    assert data["version"] == "v1"
    assert data["n_rows"] == 3
    assert data["output_path"] is None
    assert len(data["preview"]) == 3
    assert "prediction" in data["preview"][0]


def test_batch_predict_save_output(
    predict_client: tuple[TestClient, str],
    predict_env: tuple[Path, str],
) -> None:
    """save_output=true → output_path is set and file exists under OUTPUT_DIR."""
    client, model_name = predict_client
    env_path, _ = predict_env
    r = client.post(
        f"/predict/{model_name}/batch",
        files={"file": ("batch.csv", io.BytesIO(SAMPLE_BATCH_CSV), "text/csv")},
        data={"save_output": "true", "log": "false"},
    )
    assert r.status_code == 200, r.text
    data = r.json()["data"]
    output_path = data["output_path"]
    assert output_path is not None
    assert Path(output_path).exists()
    # Verify location: OUTPUT_DIR/predictions/
    expected_prefix = str(env_path / "outputs" / "predictions")
    assert output_path.startswith(expected_prefix)


# ── Logging behaviour ─────────────────────────────────────────────────────────


def test_prediction_log_written(
    predict_client: tuple[TestClient, str],
    predict_env: tuple[Path, str],
) -> None:
    """log=True → prediction_logs.jsonl grows by one line; request_id is returned."""
    client, model_name = predict_client
    env_path, _ = predict_env

    log_path = env_path / "metadata" / "prediction_logs.jsonl"
    assert log_path.read_text() == ""  # starts empty

    r = client.post(
        f"/predict/{model_name}",
        json={"input_data": VALID_INPUT, "log": True},
    )
    assert r.status_code == 200
    data = r.json()["data"]

    # response includes a request_id
    assert data["request_id"] is not None
    assert data["request_id"].startswith("req_")

    # one line written to the log
    lines = [line for line in log_path.read_text().splitlines() if line.strip()]
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["model_name"] == model_name
    assert entry["version"] == "v1"
    assert "input_hash" in entry


# ── Authentication ────────────────────────────────────────────────────────────


def test_auth_required_when_enabled(client_auth_enabled: TestClient) -> None:
    """ENABLE_API_AUTH=true + no X-API-Key → 401 on /predict/* endpoints."""
    r = client_auth_enabled.post(
        "/predict/any_model",
        json={"input_data": VALID_INPUT},
    )
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "APIKey"
