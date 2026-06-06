# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 2-B-2 tests for the Training Job API endpoints.

Test strategy mirrors test_api_datasets.py:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- ``isolated_env`` fixture redirects DATA_DIR + METADATA_DIR + MODEL_DIR to
  tmp_path so tests never pollute real metadata/uploads/models.
- All tests use the synchronous ``fastapi.testclient.TestClient``.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config.settings import get_settings

# ── Sample CSV payloads ───────────────────────────────────────────────────────

SAMPLE_CLASSIFICATION_CSV = (
    b"age,income,score,category,label\n"
    b"20,30000,55.0,A,0\n"
    b"21,32000,56.5,B,1\n"
    b"22,34000,58.0,C,0\n"
    b"23,36000,59.5,A,1\n"
    b"24,38000,61.0,B,0\n"
    b"25,40000,62.5,C,1\n"
    b"26,42000,64.0,A,0\n"
    b"27,44000,65.5,B,1\n"
    b"28,46000,67.0,C,0\n"
    b"29,48000,68.5,A,1\n"
    b"30,50000,70.0,B,0\n"
    b"31,52000,71.5,C,1\n"
    b"32,54000,73.0,A,0\n"
    b"33,56000,74.5,B,1\n"
    b"34,58000,76.0,C,0\n"
    b"35,60000,77.5,A,1\n"
    b"36,62000,79.0,B,0\n"
    b"37,64000,80.5,C,1\n"
    b"38,66000,82.0,A,0\n"
    b"39,68000,83.5,B,1\n"
    b"40,70000,85.0,C,0\n"
    b"41,72000,86.5,A,1\n"
    b"42,74000,88.0,B,0\n"
    b"43,76000,89.5,C,1\n"
    b"44,78000,91.0,A,0\n"
    b"45,80000,92.5,B,1\n"
    b"46,82000,94.0,C,0\n"
    b"47,84000,95.0,A,1\n"
    b"48,86000,93.5,B,0\n"
    b"49,88000,92.0,C,1\n"
)

SAMPLE_REGRESSION_CSV = (
    b"age,income,score,category,value\n"
    b"20,30000,55.0,A,2000.0\n"
    b"21,32000,56.5,B,2125.0\n"
    b"22,34000,58.0,C,2250.0\n"
    b"23,36000,59.5,A,2375.0\n"
    b"24,38000,61.0,B,2500.0\n"
    b"25,40000,62.5,C,2625.0\n"
    b"26,42000,64.0,A,2750.0\n"
    b"27,44000,65.5,B,2875.0\n"
    b"28,46000,67.0,C,3000.0\n"
    b"29,48000,68.5,A,3125.0\n"
    b"30,50000,70.0,B,3250.0\n"
    b"31,52000,71.5,C,3375.0\n"
    b"32,54000,73.0,A,3500.0\n"
    b"33,56000,74.5,B,3625.0\n"
    b"34,58000,76.0,C,3750.0\n"
    b"35,60000,77.5,A,3875.0\n"
    b"36,62000,79.0,B,4000.0\n"
    b"37,64000,80.5,C,4125.0\n"
    b"38,66000,82.0,A,4250.0\n"
    b"39,68000,83.5,B,4375.0\n"
    b"40,70000,85.0,C,4500.0\n"
    b"41,72000,86.5,A,4625.0\n"
    b"42,74000,88.0,B,4750.0\n"
    b"43,76000,89.5,C,4875.0\n"
    b"44,78000,91.0,A,5000.0\n"
    b"45,80000,92.5,B,5125.0\n"
    b"46,82000,94.0,C,5250.0\n"
    b"47,84000,95.0,A,5375.0\n"
    b"48,86000,93.5,B,5500.0\n"
    b"49,88000,92.0,C,5625.0\n"
)

SAMPLE_ANOMALY_CSV = (
    b"feature1,feature2,feature3\n"
    b"1.0,2.0,3.0\n"
    b"1.1,2.1,3.1\n"
    b"1.2,2.2,3.2\n"
    b"1.3,2.3,3.3\n"
    b"1.4,2.4,3.4\n"
    b"1.5,2.5,3.5\n"
    b"1.6,2.6,3.6\n"
    b"1.7,2.7,3.7\n"
    b"1.8,2.8,3.8\n"
    b"1.9,2.9,3.9\n"
    b"2.0,3.0,4.0\n"
    b"2.1,3.1,4.1\n"
    b"2.2,3.2,4.2\n"
    b"2.3,3.3,4.3\n"
    b"2.4,3.4,4.4\n"
    b"2.5,3.5,4.5\n"
    b"2.6,3.6,4.6\n"
    b"2.7,3.7,4.7\n"
    b"2.8,3.8,4.8\n"
    b"2.9,3.9,4.9\n"
    b"3.0,4.0,5.0\n"
    b"3.1,4.1,5.1\n"
    b"3.2,4.2,5.2\n"
    b"3.3,4.3,5.3\n"
    b"3.4,4.4,5.4\n"
    b"3.5,4.5,5.5\n"
    b"3.6,4.6,5.6\n"
    b"3.7,4.7,5.7\n"
    b"3.8,4.8,5.8\n"
    b"3.9,4.9,5.9\n"
)

# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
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
    """Default TestClient with fresh isolated env and auth disabled."""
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


# ── Upload helper ─────────────────────────────────────────────────────────────


def _register_dataset(client, csv_bytes: bytes, *, task: str, target: str | None, name: str) -> str:
    import io

    data = {"dataset_name": name, "task": task}
    if target:
        data["target"] = target
    r = client.post(
        "/datasets/upload",
        files={"file": (f"{name}.csv", io.BytesIO(csv_bytes), "text/csv")},
        data=data,
    )
    assert r.status_code == 201, f"Dataset upload failed: {r.text}"
    return r.json()["data"]["dataset_id"]


# ── POST /training/jobs — success ────────────────────────────────────────────


def test_create_job_classification_success(client: TestClient) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_CLASSIFICATION_CSV,
        task="classification",
        target="label",
        name="classification_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "test_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["status"] == "success"
    assert data["result_model_name"] is not None
    assert data["result_version"] is not None
    assert data["result_version"].startswith("v")
    assert isinstance(data["metrics_summary"], dict)
    assert data["metrics_summary"]
    assert re.fullmatch(r"^tj_\d{8}_\d{4}$", data["job_id"])


def test_create_job_regression_success(client: TestClient) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_REGRESSION_CSV,
        task="regression",
        target="value",
        name="regression_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "regression_model",
            "task": "regression",
            "target": "value",
            "models": ["linear_regression"],
        },
    )
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["status"] == "success"
    assert isinstance(data["metrics_summary"], dict)


def test_create_job_anomaly_success(client: TestClient) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_ANOMALY_CSV,
        task="anomaly",
        target=None,
        name="anomaly_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "anomaly_model",
            "task": "anomaly",
            "models": ["isolation_forest"],
        },
    )
    assert r.status_code == 201
    assert r.json()["data"]["status"] == "success"


# ── POST /training/jobs — failures ───────────────────────────────────────────


def test_create_job_missing_target_fails(client: TestClient) -> None:
    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": "ds_99999999_9999",
            "model_name": "missing_target_model",
            "task": "classification",
            "models": ["logistic_regression"],
        },
    )
    assert r.status_code == 422
    assert r.json()["success"] is False


def test_anomaly_target_optional(client: TestClient) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_ANOMALY_CSV,
        task="anomaly",
        target=None,
        name="anomaly_optional_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "anomaly_optional_model",
            "task": "anomaly",
            "models": ["isolation_forest"],
        },
    )
    assert r.status_code == 201
    assert r.json()["data"]["status"] == "success"


def test_create_job_invalid_dataset_id(client: TestClient) -> None:
    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": "ds_99999999_9999",
            "model_name": "missing_dataset_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── GET /training/jobs ────────────────────────────────────────────────────────


def test_list_jobs_empty(client: TestClient) -> None:
    r = client.get("/training/jobs")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["data"] == []


def test_list_jobs_after_create(client: TestClient) -> None:
    cls_dataset_id = _register_dataset(
        client,
        SAMPLE_CLASSIFICATION_CSV,
        task="classification",
        target="label",
        name="classification_list_ds",
    )
    cls_job = client.post(
        "/training/jobs",
        json={
            "dataset_id": cls_dataset_id,
            "model_name": "classification_list_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert cls_job.status_code == 201
    cls_job_id = cls_job.json()["data"]["job_id"]

    reg_dataset_id = _register_dataset(
        client,
        SAMPLE_REGRESSION_CSV,
        task="regression",
        target="value",
        name="regression_list_ds",
    )
    reg_job = client.post(
        "/training/jobs",
        json={
            "dataset_id": reg_dataset_id,
            "model_name": "regression_list_model",
            "task": "regression",
            "target": "value",
            "models": ["linear_regression"],
        },
    )
    assert reg_job.status_code == 201
    reg_job_id = reg_job.json()["data"]["job_id"]

    r = client.get("/training/jobs")
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 2
    assert data[0]["job_id"] == reg_job_id
    assert data[1]["job_id"] == cls_job_id
    for field in ("job_id", "dataset_id", "model_name", "task", "status", "created_at"):
        assert field in data[0]


# ── GET /training/jobs/{job_id} ──────────────────────────────────────────────


def test_get_job_detail_success(client: TestClient) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_CLASSIFICATION_CSV,
        task="classification",
        target="label",
        name="detail_ds",
    )
    create = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "detail_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert create.status_code == 201
    job_id = create.json()["data"]["job_id"]

    r = client.get(f"/training/jobs/{job_id}")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["job_id"] == job_id
    assert isinstance(data["selected_models"], list)
    assert isinstance(data["metrics_summary"], dict)


def test_get_job_detail_not_found(client: TestClient) -> None:
    r = client.get("/training/jobs/tj_99999999_9999")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── Registry persistence ─────────────────────────────────────────────────────


def test_promote_true_sets_production(client: TestClient, isolated_env: Path) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_CLASSIFICATION_CSV,
        task="classification",
        target="label",
        name="promote_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "promoted_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
            "promote": True,
        },
    )
    assert r.status_code == 201
    data = r.json()["data"]

    registry = json.loads((isolated_env / "metadata" / "model_registry.json").read_text())
    record = next(
        item
        for item in registry
        if item["model_name"] == data["result_model_name"] and item["version"] == data["result_version"]
    )
    assert record["status"] == "production"


# ── Authentication ────────────────────────────────────────────────────────────


def test_auth_required_when_enabled(client_auth_enabled: TestClient) -> None:
    r = client_auth_enabled.get("/training/jobs")
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "APIKey"


# ── Persistence + validation ─────────────────────────────────────────────────


def test_create_job_persists_to_registry(client: TestClient, isolated_env: Path) -> None:
    ds_id = _register_dataset(
        client,
        SAMPLE_CLASSIFICATION_CSV,
        task="classification",
        target="label",
        name="persist_ds",
    )

    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": ds_id,
            "model_name": "persist_model",
            "task": "classification",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert r.status_code == 201
    job_id = r.json()["data"]["job_id"]

    records = json.loads((isolated_env / "metadata" / "training_jobs.json").read_text())
    assert len(records) == 1
    assert records[0]["job_id"] == job_id


def test_create_job_invalid_task_fails(client: TestClient) -> None:
    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": "ds_99999999_9999",
            "model_name": "invalid_task_model",
            "task": "clustering",
            "target": "label",
            "models": ["logistic_regression"],
        },
    )
    assert r.status_code == 422
    assert r.json()["success"] is False


# ── Phase 6-G: workspace / template context fields ────────────────────────────


def test_training_request_accepts_workspace_context(client: TestClient) -> None:
    """POST /training/jobs with workspace_id/template_id returns 404 (dataset not found),
    NOT 422 — proving the new optional fields are accepted by the schema."""
    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": "ds_nonexistent_9999",
            "model_name": "ws_context_model",
            "task": "classification",
            "target": "label",
            "workspace_id": "ws_alpha",
            "template_id": "tmpl_sales_v1",
            "model_type_code": "sales_drop",
        },
    )
    # 404 means the new fields were accepted; 422 would mean schema rejection
    assert r.status_code == 404
    assert r.json()["success"] is False


def test_training_without_context_still_works(client: TestClient) -> None:
    """POST /training/jobs without optional context fields still returns 404 (backward compat)."""
    r = client.post(
        "/training/jobs",
        json={
            "dataset_id": "ds_nonexistent_backward",
            "model_name": "compat_model",
            "task": "classification",
            "target": "label",
        },
    )
    # 404 = dataset not found; backward-compat request is schema-valid
    assert r.status_code == 404
