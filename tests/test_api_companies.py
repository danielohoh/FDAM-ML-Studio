# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 6-C tests for the Company API (GET/POST/PUT /companies).

Uses isolated SQLite per test via SYNC_DATABASE_URL monkeypatch.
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


class TestCompanyCreate:
    def test_create_success(self, client: TestClient):
        resp = client.post("/companies", json={
            "company_id": "C001",
            "company_name": "A치킨 본사",
            "business_type": "외식 프랜차이즈",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["company_id"] == "C001"
        assert data["data"]["company_name"] == "A치킨 본사"
        assert data["data"]["business_type"] == "외식 프랜차이즈"
        assert data["data"]["workspace_id"] == "default"

    def test_create_with_workspace_id(self, client: TestClient):
        resp = client.post("/companies", json={
            "company_id": "C002",
            "company_name": "B커피 본사",
            "workspace_id": "ws_test",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["workspace_id"] == "ws_test"

    def test_create_duplicate_returns_409(self, client: TestClient):
        client.post("/companies", json={"company_id": "DUP", "company_name": "첫 번째"})
        resp = client.post("/companies", json={"company_id": "DUP", "company_name": "두 번째"})
        assert resp.status_code == 409

    def test_create_missing_required_returns_422(self, client: TestClient):
        resp = client.post("/companies", json={"company_name": "이름만"})
        assert resp.status_code == 422


class TestCompanyList:
    def test_list_empty(self, client: TestClient):
        resp = client.get("/companies")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_multiple(self, client: TestClient):
        for i in range(3):
            client.post("/companies", json={
                "company_id": f"C{i:03d}",
                "company_name": f"회사 {i}",
            })
        resp = client.get("/companies")
        assert resp.status_code == 200
        assert len(resp.json()["data"]) == 3

    def test_list_filter_by_workspace_id(self, client: TestClient):
        client.post("/companies", json={"company_id": "C_WS1", "company_name": "WS1 회사", "workspace_id": "ws1"})
        client.post("/companies", json={"company_id": "C_WS2", "company_name": "WS2 회사", "workspace_id": "ws2"})
        resp = client.get("/companies?workspace_id=ws1")
        assert resp.status_code == 200
        companies = resp.json()["data"]
        assert len(companies) == 1
        assert companies[0]["company_id"] == "C_WS1"


class TestCompanyGet:
    def test_get_existing(self, client: TestClient):
        client.post("/companies", json={"company_id": "GET_CO", "company_name": "조회 회사"})
        resp = client.get("/companies/GET_CO")
        assert resp.status_code == 200
        assert resp.json()["data"]["company_id"] == "GET_CO"

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/companies/GHOST")
        assert resp.status_code == 404


class TestCompanyUpdate:
    def test_update_name(self, client: TestClient):
        client.post("/companies", json={"company_id": "UPD_CO", "company_name": "원래"})
        resp = client.put("/companies/UPD_CO", json={"company_name": "변경됨"})
        assert resp.status_code == 200
        assert resp.json()["data"]["company_name"] == "변경됨"

    def test_update_nonexistent_returns_404(self, client: TestClient):
        resp = client.put("/companies/GHOST", json={"company_name": "없는 것"})
        assert resp.status_code == 404
