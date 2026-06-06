"""Phase 2-B-1 tests for the Dataset API endpoints.

Test strategy mirrors test_api_health.py:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- ``isolated_env`` fixture redirects DATA_DIR + METADATA_DIR to tmp_path so
  tests never pollute real metadata/uploads.
- All tests use the synchronous ``fastapi.testclient.TestClient``.
"""
from __future__ import annotations

import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config.settings import get_settings

# ── Sample CSV payloads ───────────────────────────────────────────────────────

SAMPLE_CSV = (
    b"store_id,sales,target\n"
    b"1,100,0\n"
    b"2,200,1\n"
    b"3,150,1\n"
    b"4,175,0\n"
    b"5,225,1\n"
)

ANOMALY_CSV = (
    b"feature1,feature2,feature3\n"
    b"1.0,2.0,3.0\n"
    b"1.1,2.1,3.1\n"
    b"1.2,2.2,3.2\n"
)

# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Force a fresh Settings instance for every test."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect DATA_DIR and METADATA_DIR to tmp_path; pre-create dirs."""
    data_dir = tmp_path / "data"
    metadata_dir = tmp_path / "metadata"
    (data_dir / "uploads").mkdir(parents=True)
    metadata_dir.mkdir()
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")

    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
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


def _post_csv(
    client: TestClient,
    *,
    content: bytes = SAMPLE_CSV,
    filename: str = "test.csv",
    dataset_name: str = "test_ds",
    task: str = "classification",
    target: str | None = "target",
    headers: dict[str, str] | None = None,
):
    """POST multipart/form-data with a CSV file to /datasets/upload."""
    data: dict[str, str] = {"dataset_name": dataset_name, "task": task}
    if target is not None:
        data["target"] = target
    return client.post(
        "/datasets/upload",
        files={"file": (filename, io.BytesIO(content), "text/csv")},
        data=data,
        headers=headers or {},
    )


# ── POST /datasets/upload — success ──────────────────────────────────────────


def test_upload_csv_success(client: TestClient) -> None:
    r = _post_csv(client)
    assert r.status_code == 201
    body = r.json()
    assert body["success"] is True
    assert body["data"]["dataset_id"].startswith("ds_")


def test_upload_response_schema(client: TestClient) -> None:
    r = _post_csv(client)
    assert r.status_code == 201
    data = r.json()["data"]
    # Every DatasetDetailResponse field must be present.
    for field in (
        "dataset_id",
        "dataset_name",
        "source_type",
        "source_path",
        "original_filename",
        "file_hash",
        "row_count",
        "column_count",
        "schema_json",
        "missing_summary",
        "created_at",
        "created_by",
    ):
        assert field in data, f"missing field: {field}"
    assert data["row_count"] == 5
    assert data["column_count"] == 3
    assert data["source_type"] == "csv"
    assert data["original_filename"] == "test.csv"
    assert len(data["file_hash"]) == 64  # SHA-256 hex digest
    assert "target" in data["schema_json"]


# ── POST /datasets/upload — failures ─────────────────────────────────────────


def test_upload_rejects_non_csv(client: TestClient) -> None:
    r = client.post(
        "/datasets/upload",
        files={
            "file": (
                "data.xlsx",
                io.BytesIO(b"PK binary content"),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
        data={"dataset_name": "x", "task": "classification", "target": "target"},
    )
    assert r.status_code == 415
    assert r.json()["success"] is False


def test_upload_invalid_task(client: TestClient) -> None:
    r = _post_csv(client, task="invalid_task")
    assert r.status_code == 422
    body = r.json()
    assert body["success"] is False


def test_upload_missing_target_for_classification(client: TestClient) -> None:
    """classification without target → 422."""
    r = _post_csv(client, task="classification", target=None)
    assert r.status_code == 422
    assert r.json()["success"] is False


def test_anomaly_task_target_optional(client: TestClient) -> None:
    """anomaly task with no target → 201 (target is optional for anomaly)."""
    r = _post_csv(
        client,
        content=ANOMALY_CSV,
        dataset_name="anomaly_ds",
        task="anomaly",
        target=None,
    )
    assert r.status_code == 201
    assert r.json()["data"]["row_count"] == 3


# ── GET /datasets ─────────────────────────────────────────────────────────────


def test_list_datasets_returns_200(client: TestClient) -> None:
    r = client.get("/datasets")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert isinstance(body["data"], list)
    assert body["data"] == []  # starts empty in isolated env


def test_list_datasets_includes_uploaded(client: TestClient) -> None:
    upload = _post_csv(client)
    assert upload.status_code == 201
    uploaded_id = upload.json()["data"]["dataset_id"]

    r = client.get("/datasets")
    assert r.status_code == 200
    ids = [item["dataset_id"] for item in r.json()["data"]]
    assert uploaded_id in ids
    # Verify DatasetListItemResponse fields are all present.
    first = r.json()["data"][0]
    for field in ("dataset_id", "dataset_name", "source_type", "row_count", "column_count", "created_at"):
        assert field in first


# ── GET /datasets/{dataset_id} ────────────────────────────────────────────────


def test_get_dataset_detail_success(client: TestClient) -> None:
    upload = _post_csv(client)
    dataset_id = upload.json()["data"]["dataset_id"]

    r = client.get(f"/datasets/{dataset_id}")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["dataset_id"] == dataset_id
    assert "schema_json" in data


def test_get_dataset_detail_not_found(client: TestClient) -> None:
    r = client.get("/datasets/ds_99999999_9999")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── GET /datasets/{dataset_id}/preview ───────────────────────────────────────


def test_get_dataset_preview_success(client: TestClient) -> None:
    upload = _post_csv(client)
    dataset_id = upload.json()["data"]["dataset_id"]

    r = client.get(f"/datasets/{dataset_id}/preview")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["dataset_id"] == dataset_id
    assert data["row_count"] == 5
    assert data["preview_limit"] == 5  # 5 rows exist; default limit=10
    assert data["columns"] == ["store_id", "sales", "target"]
    assert len(data["rows"]) == 5
    assert data["rows"][0]["store_id"] == 1


def test_get_dataset_preview_limit(client: TestClient) -> None:
    upload = _post_csv(client)
    dataset_id = upload.json()["data"]["dataset_id"]

    r = client.get(f"/datasets/{dataset_id}/preview?limit=3")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["preview_limit"] == 3
    assert len(data["rows"]) == 3


def test_get_dataset_preview_not_found(client: TestClient) -> None:
    r = client.get("/datasets/ds_99999999_9999/preview")
    assert r.status_code == 404
    assert r.json()["success"] is False


# ── Authentication ────────────────────────────────────────────────────────────


def test_auth_required_when_enabled(client_auth_enabled: TestClient) -> None:
    """ENABLE_API_AUTH=true + no X-API-Key → 401 on dataset endpoints."""
    r = client_auth_enabled.get("/datasets")
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "APIKey"


# ── Phase 6-G: workspace context fields ───────────────────────────────────────


def test_upload_with_workspace_id(client: TestClient) -> None:
    """Dataset upload with workspace_id stores it in the response."""
    import io
    r = client.post(
        "/datasets/upload",
        files={"file": ("ws_test.csv", io.BytesIO(SAMPLE_CSV), "text/csv")},
        data={
            "dataset_name": "ws_test",
            "task": "classification",
            "target": "target",
            "workspace_id": "ws_alpha",
            "template_id": "tmpl_sales_v1",
        },
    )
    assert r.status_code == 201
    body = r.json()
    assert body["success"] is True
    data = body["data"]
    # Workspace context round-trips through the response
    assert data.get("workspace_id") == "ws_alpha"
    assert data.get("template_id") == "tmpl_sales_v1"


def test_upload_without_workspace_still_works(client: TestClient) -> None:
    """Existing uploads without workspace_id still succeed (backward compat)."""
    r = _post_csv(client)
    assert r.status_code == 201
    body = r.json()
    assert body["success"] is True
    # workspace_id is absent or None — backward compat
    data = body["data"]
    assert data.get("workspace_id") is None


def test_list_datasets_includes_context_fields(client: TestClient) -> None:
    """GET /datasets list response includes optional Phase 6-G context fields."""
    import io
    # Upload a dataset with workspace context
    client.post(
        "/datasets/upload",
        files={"file": ("ctx_test.csv", io.BytesIO(SAMPLE_CSV), "text/csv")},
        data={
            "dataset_name": "ctx_ds",
            "task": "classification",
            "target": "target",
            "workspace_id": "ws_beta",
            "model_type_code": "sales_drop",
        },
    )
    r = client.get("/datasets")
    assert r.status_code == 200
    items = r.json()["data"]
    assert len(items) >= 1
    ctx_ds = next((d for d in items if d["dataset_name"] == "ctx_ds"), None)
    assert ctx_ds is not None
    assert ctx_ds["workspace_id"] == "ws_beta"
    assert ctx_ds["model_type_code"] == "sales_drop"
