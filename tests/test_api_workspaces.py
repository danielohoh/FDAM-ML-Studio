# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 6-C tests for the Workspace API (GET/POST/PUT/DELETE /workspaces).

Test strategy:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- ``isolated_env`` redirects all file-based state to tmp_path.
- ``db_url`` fixture provides an isolated SQLite file per test so DB state
  is never shared across tests.
- TestClient is created fresh per test with SYNC_DATABASE_URL pointing to
  the isolated SQLite file.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config.settings import get_settings

# ── Fixtures ──────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect all file-based dirs + use isolated SQLite DB."""
    data_dir = tmp_path / "data"
    metadata_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    (data_dir / "uploads").mkdir(parents=True)
    metadata_dir.mkdir()
    model_dir.mkdir()
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "training_jobs.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    (metadata_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")

    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("SYNC_DATABASE_URL", f"sqlite:///{db_path}")
    get_settings.cache_clear()
    return tmp_path


@pytest.fixture
def client(isolated_env: Path) -> TestClient:
    return TestClient(create_app())


# ── Tests ─────────────────────────────────────────────────────────────────────


class TestWorkspaceCreate:
    def test_create_workspace_success(self, client: TestClient):
        resp = client.post("/workspaces", json={
            "workspace_id": "ws_test",
            "workspace_name": "테스트 워크스페이스",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["workspace_id"] == "ws_test"
        assert data["data"]["workspace_name"] == "테스트 워크스페이스"
        assert data["data"]["description"] is None
        assert "created_at" in data["data"]

    def test_create_workspace_with_description(self, client: TestClient):
        resp = client.post("/workspaces", json={
            "workspace_id": "ws_desc",
            "workspace_name": "설명 있는 워크스페이스",
            "description": "테스트용 워크스페이스입니다.",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["description"] == "테스트용 워크스페이스입니다."

    def test_create_workspace_duplicate_returns_409(self, client: TestClient):
        client.post("/workspaces", json={
            "workspace_id": "ws_dup",
            "workspace_name": "첫 번째",
        })
        resp = client.post("/workspaces", json={
            "workspace_id": "ws_dup",
            "workspace_name": "두 번째 (중복)",
        })
        assert resp.status_code == 409

    def test_create_workspace_missing_required_field_returns_422(self, client: TestClient):
        resp = client.post("/workspaces", json={"workspace_name": "이름만"})
        assert resp.status_code == 422

    def test_create_workspace_empty_id_returns_422(self, client: TestClient):
        resp = client.post("/workspaces", json={
            "workspace_id": "",
            "workspace_name": "Valid name",
        })
        assert resp.status_code == 422


class TestWorkspaceList:
    def test_list_empty(self, client: TestClient):
        resp = client.get("/workspaces")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"] == []

    def test_list_multiple(self, client: TestClient):
        for i in range(3):
            client.post("/workspaces", json={
                "workspace_id": f"ws_{i}",
                "workspace_name": f"워크스페이스 {i}",
            })
        resp = client.get("/workspaces")
        assert resp.status_code == 200
        assert len(resp.json()["data"]) == 3


class TestWorkspaceGet:
    def test_get_existing(self, client: TestClient):
        client.post("/workspaces", json={
            "workspace_id": "ws_get",
            "workspace_name": "조회 테스트",
        })
        resp = client.get("/workspaces/ws_get")
        assert resp.status_code == 200
        assert resp.json()["data"]["workspace_id"] == "ws_get"

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/workspaces/does_not_exist")
        assert resp.status_code == 404
        assert resp.json()["success"] is False


class TestWorkspaceUpdate:
    def test_update_name(self, client: TestClient):
        client.post("/workspaces", json={
            "workspace_id": "ws_upd",
            "workspace_name": "원래 이름",
        })
        resp = client.put("/workspaces/ws_upd", json={"workspace_name": "새 이름"})
        assert resp.status_code == 200
        assert resp.json()["data"]["workspace_name"] == "새 이름"

    def test_update_nonexistent_returns_404(self, client: TestClient):
        resp = client.put("/workspaces/ghost", json={"workspace_name": "없는 것"})
        assert resp.status_code == 404


class TestWorkspaceDelete:
    def test_delete_existing(self, client: TestClient):
        client.post("/workspaces", json={
            "workspace_id": "ws_del",
            "workspace_name": "삭제 대상",
        })
        resp = client.delete("/workspaces/ws_del")
        assert resp.status_code == 200
        assert resp.json()["success"] is True
        # Confirm gone
        assert client.get("/workspaces/ws_del").status_code == 404

    def test_delete_nonexistent_returns_404(self, client: TestClient):
        resp = client.delete("/workspaces/ghost")
        assert resp.status_code == 404
