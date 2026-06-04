# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 2-B-3 tests for the Model Registry API endpoints.

Test strategy mirrors test_api_training.py:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- ``isolated_env`` redirects DATA_DIR + METADATA_DIR + MODEL_DIR to tmp_path
  so tests never pollute real metadata/uploads/models.
- ``populated_client`` pre-writes 4 ModelRecord-shaped dicts to
  ``metadata/model_registry.json`` then returns a TestClient. This avoids
  the slow path of actually running training to obtain real model records.
- All tests use the synchronous ``fastapi.testclient.TestClient``.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config.settings import get_settings

# ── Sample model record factory ──────────────────────────────────────────────


def _make_record(**overrides) -> dict:
    """Produce a default ModelRecord-shaped dict; override any field by kwarg."""
    base: dict = {
        "model_name": "test_classifier",
        "version": "v1",
        "task": "classification",
        "algorithm": "random_forest",
        "status": "staging",
        "model_dir": "/tmp/test/test_classifier/v1",
        "primary_metric": "f1",
        "primary_value": 0.75,
        "created_at": "2026-06-01T10:00:00+09:00",
        "metrics": {"f1": 0.75, "precision": 0.80, "recall": 0.70},
        "feature_schema": {
            "numeric_features": ["age", "income"],
            "categorical_features": ["category"],
            "excluded_features": [],
            "leakage_warnings": [],
            "total_feature_count": 3,
        },
    }
    base.update(overrides)
    return base


# Four records in oldest-first order: tc-v1, tc-v2, tr-v1, tc-v3.
# Layout guarantees:
#   - test_classifier latest_version (v3) != production_version (v2)
#   - test_regressor has NO production version → null in summary
SAMPLE_MODEL_RECORDS: list[dict] = [
    _make_record(
        model_name="test_classifier",
        version="v1",
        status="staging",
        algorithm="random_forest",
        primary_value=0.75,
        created_at="2026-06-01T10:00:00+09:00",
        metrics={"f1": 0.75, "precision": 0.80, "recall": 0.70},
    ),
    _make_record(
        model_name="test_classifier",
        version="v2",
        status="production",
        algorithm="lightgbm",
        primary_value=0.85,
        created_at="2026-06-02T10:00:00+09:00",
        metrics={"f1": 0.85, "precision": 0.88, "recall": 0.82},
    ),
    _make_record(
        model_name="test_regressor",
        version="v1",
        task="regression",
        status="experiment",
        algorithm="linear_regression",
        primary_metric="rmse",
        primary_value=1234.56,
        created_at="2026-06-03T10:00:00+09:00",
        metrics={"rmse": 1234.56, "mae": 890.12, "r2": 0.65},
    ),
    _make_record(
        model_name="test_classifier",
        version="v3",
        status="staging",
        algorithm="xgboost",
        primary_value=0.80,
        created_at="2026-06-04T10:00:00+09:00",
        metrics={"f1": 0.80, "precision": 0.83, "recall": 0.78},
    ),
]


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Force a fresh Settings instance for every test."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect DATA_DIR, METADATA_DIR, MODEL_DIR to tmp_path; init empty JSON files."""
    data_dir = tmp_path / "data"
    metadata_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    (data_dir / "uploads").mkdir(parents=True)
    metadata_dir.mkdir()
    model_dir.mkdir()
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "training_jobs.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "model_registry.json").write_text("[]", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    get_settings.cache_clear()
    return tmp_path


@pytest.fixture
def client(isolated_env: Path) -> TestClient:
    """Default TestClient with empty registry and auth disabled."""
    return TestClient(create_app())


@pytest.fixture
def populated_client(isolated_env: Path) -> TestClient:
    """TestClient with model_registry.json pre-populated with 4 records.

    Records (oldest-first, matching list_models() return order):
      1. test_classifier v1 → staging      (random_forest, f1=0.75)
      2. test_classifier v2 → production   (lightgbm,      f1=0.85)
      3. test_regressor  v1 → experiment   (linear_regression, rmse=1234.56)
      4. test_classifier v3 → staging      (xgboost,       f1=0.80)
    """
    registry_path = isolated_env / "metadata" / "model_registry.json"
    registry_path.write_text(
        json.dumps(SAMPLE_MODEL_RECORDS, indent=2),
        encoding="utf-8",
    )
    return TestClient(create_app())


@pytest.fixture
def client_auth_enabled(
    isolated_env: Path, monkeypatch: pytest.MonkeyPatch
) -> TestClient:
    """TestClient with ENABLE_API_AUTH=true and a fixed test key."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    return TestClient(create_app())


# ── GET /models — grouped summary ────────────────────────────────────────────


def test_list_models_empty(client: TestClient) -> None:
    """Empty registry → 200 with empty data array."""
    r = client.get("/models")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["data"] == []


def test_list_models_grouped_summary(populated_client: TestClient) -> None:
    """Verifies grouping, insertion order, and all summary fields.

    - 2 groups (test_classifier first, test_regressor second)
    - test_classifier has 3 versions: latest=v3 (xgboost, 0.80), production=v2
    - Critically: latest_version (v3) != production_version (v2)
    """
    r = populated_client.get("/models")
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 2

    # Insertion order: test_classifier (tc-v1 written first) appears before test_regressor
    assert data[0]["model_name"] == "test_classifier"
    assert data[1]["model_name"] == "test_regressor"

    tc = data[0]
    assert tc["task"] == "classification"
    assert tc["version_count"] == 3
    assert tc["latest_version"] == "v3"
    assert tc["production_version"] == "v2"
    assert tc["latest_version"] != tc["production_version"]  # key assertion
    assert tc["latest_status"] == "staging"
    assert tc["latest_algorithm"] == "xgboost"
    assert tc["latest_primary_metric"] == "f1"
    assert tc["latest_primary_value"] == 0.80
    assert tc["latest_created_at"] == "2026-06-04T10:00:00+09:00"


def test_list_models_null_production_when_none(
    populated_client: TestClient,
) -> None:
    """test_regressor has no production version → production_version is null."""
    r = populated_client.get("/models")
    assert r.status_code == 200
    tr = next(d for d in r.json()["data"] if d["model_name"] == "test_regressor")
    assert tr["production_version"] is None
    assert tr["version_count"] == 1
    assert tr["latest_version"] == "v1"
    assert tr["latest_status"] == "experiment"
    assert tr["task"] == "regression"
    assert tr["latest_algorithm"] == "linear_regression"
    assert tr["latest_primary_metric"] == "rmse"


# ── GET /models/{model_name} — versions list ─────────────────────────────────


def test_list_versions_success(populated_client: TestClient) -> None:
    """GET /models/test_classifier returns all 3 versions, oldest first."""
    r = populated_client.get("/models/test_classifier")
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 3
    assert [v["version"] for v in data] == ["v1", "v2", "v3"]
    # Verify ModelVersionResponse shape (10 fields)
    expected_keys = {
        "model_name", "version", "task", "algorithm", "status",
        "primary_metric", "primary_value", "metrics", "model_dir", "created_at",
    }
    assert set(data[0].keys()) == expected_keys
    # Spot-check v2 (production)
    v2 = data[1]
    assert v2["model_name"] == "test_classifier"
    assert v2["status"] == "production"
    assert v2["algorithm"] == "lightgbm"
    assert v2["primary_value"] == 0.85


def test_list_versions_not_found(populated_client: TestClient) -> None:
    """Unknown model_name → 404."""
    r = populated_client.get("/models/nonexistent_model")
    assert r.status_code == 404
    body = r.json()
    assert body["success"] is False
    assert "nonexistent_model" in body["message"]


# ── GET /models/{model_name}/{version} — full detail ─────────────────────────


def test_get_detail_success(populated_client: TestClient) -> None:
    """Returns all 11 ModelRecord fields including feature_schema."""
    r = populated_client.get("/models/test_classifier/v2")
    assert r.status_code == 200
    data = r.json()["data"]
    expected_keys = {
        "model_name", "version", "task", "algorithm", "status", "model_dir",
        "primary_metric", "primary_value", "created_at", "metrics", "feature_schema",
    }
    assert set(data.keys()) == expected_keys
    assert data["version"] == "v2"
    assert data["status"] == "production"
    assert data["algorithm"] == "lightgbm"
    assert data["primary_value"] == 0.85
    assert data["metrics"] == {"f1": 0.85, "precision": 0.88, "recall": 0.82}
    assert data["feature_schema"]["total_feature_count"] == 3
    assert data["feature_schema"]["numeric_features"] == ["age", "income"]


def test_get_detail_404_unknown_name(populated_client: TestClient) -> None:
    """Unknown model_name → 404."""
    r = populated_client.get("/models/ghost/v1")
    assert r.status_code == 404
    assert r.json()["success"] is False


def test_get_detail_404_unknown_version(populated_client: TestClient) -> None:
    """Known model_name but unknown version → 404."""
    r = populated_client.get("/models/test_classifier/v99")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── POST /models/{model_name}/{version}/promote ──────────────────────────────


def test_promote_sets_status_production(
    populated_client: TestClient, isolated_env: Path
) -> None:
    """Promoting test_regressor v1 sets status=production, persisted to disk."""
    r = populated_client.post("/models/test_regressor/v1/promote")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "production"

    registry = json.loads(
        (isolated_env / "metadata" / "model_registry.json").read_text()
    )
    tr_v1 = next(
        rec for rec in registry
        if rec["model_name"] == "test_regressor" and rec["version"] == "v1"
    )
    assert tr_v1["status"] == "production"


def test_promote_demotes_previous_production(
    populated_client: TestClient, isolated_env: Path
) -> None:
    """Promoting tc-v1 demotes tc-v2 (production → staging); tc-v3 unchanged."""
    r = populated_client.post("/models/test_classifier/v1/promote")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "production"

    registry = json.loads(
        (isolated_env / "metadata" / "model_registry.json").read_text()
    )
    by_version = {
        (rec["model_name"], rec["version"]): rec for rec in registry
    }
    assert by_version[("test_classifier", "v1")]["status"] == "production"
    assert by_version[("test_classifier", "v2")]["status"] == "staging"  # demoted
    assert by_version[("test_classifier", "v3")]["status"] == "staging"  # unchanged
    assert by_version[("test_regressor", "v1")]["status"] == "experiment"  # untouched


def test_promote_404_when_not_found(populated_client: TestClient) -> None:
    """Promoting an unknown (name, version) pair → 404."""
    r = populated_client.post("/models/ghost/v1/promote")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── POST /models/{model_name}/{version}/archive ──────────────────────────────


def test_archive_success_for_staging(
    populated_client: TestClient, isolated_env: Path
) -> None:
    """Archiving a staging version succeeds and persists status=archived."""
    r = populated_client.post("/models/test_classifier/v1/archive")
    assert r.status_code == 200
    assert r.json()["data"]["status"] == "archived"

    registry = json.loads(
        (isolated_env / "metadata" / "model_registry.json").read_text()
    )
    tc_v1 = next(
        rec for rec in registry
        if rec["model_name"] == "test_classifier" and rec["version"] == "v1"
    )
    assert tc_v1["status"] == "archived"


def test_archive_blocked_when_production(
    populated_client: TestClient, isolated_env: Path
) -> None:
    """Archiving a production version → 400; on-disk state unchanged."""
    r = populated_client.post("/models/test_classifier/v2/archive")
    assert r.status_code == 400
    body = r.json()
    assert body["success"] is False
    assert "Cannot archive a production model" in body["message"]
    assert "Promote another version" in body["message"]

    # On-disk state must remain unchanged
    registry = json.loads(
        (isolated_env / "metadata" / "model_registry.json").read_text()
    )
    tc_v2 = next(
        rec for rec in registry
        if rec["model_name"] == "test_classifier" and rec["version"] == "v2"
    )
    assert tc_v2["status"] == "production"


def test_archive_404_when_not_found(populated_client: TestClient) -> None:
    """Archiving an unknown (name, version) pair → 404."""
    r = populated_client.post("/models/ghost/v1/archive")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── Authentication ────────────────────────────────────────────────────────────


def test_auth_required_when_enabled(client_auth_enabled: TestClient) -> None:
    """ENABLE_API_AUTH=true + no X-API-Key → 401 on /models."""
    r = client_auth_enabled.get("/models")
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "APIKey"
