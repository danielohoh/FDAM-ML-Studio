# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 6-C tests for the Brand API.

Covers:
  POST   /companies/{company_id}/brands
  GET    /companies/{company_id}/brands
  GET    /brands/{brand_id}
  PUT    /brands/{brand_id}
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


@pytest.fixture
def client_with_company(client: TestClient) -> TestClient:
    """TestClient with a pre-created company 'C_TEST'."""
    client.post("/companies", json={"company_id": "C_TEST", "company_name": "테스트 회사"})
    return client


# ── Tests ─────────────────────────────────────────────────────────────────────


class TestBrandCreateViaCompany:
    def test_create_brand_success(self, client_with_company: TestClient):
        resp = client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B001",
            "brand_name": "A치킨",
            "industry_type": "chicken",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["brand_id"] == "B001"
        assert data["data"]["company_id"] == "C_TEST"
        assert data["data"]["brand_name"] == "A치킨"
        assert data["data"]["industry_type"] == "chicken"

    def test_create_brand_company_not_found_returns_404(self, client: TestClient):
        resp = client.post("/companies/GHOST/brands", json={
            "brand_id": "B_GHOST",
            "brand_name": "없는 회사의 브랜드",
        })
        assert resp.status_code == 404

    def test_create_brand_duplicate_id_returns_409(self, client_with_company: TestClient):
        client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B_DUP",
            "brand_name": "원래 브랜드",
        })
        resp = client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B_DUP",
            "brand_name": "중복 브랜드",
        })
        assert resp.status_code == 409

    def test_create_brand_missing_required_returns_422(self, client_with_company: TestClient):
        resp = client_with_company.post("/companies/C_TEST/brands", json={
            "brand_name": "브랜드 이름만",
        })
        assert resp.status_code == 422


class TestBrandListByCompany:
    def test_list_empty(self, client_with_company: TestClient):
        resp = client_with_company.get("/companies/C_TEST/brands")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_brands_for_company(self, client_with_company: TestClient):
        for i in range(3):
            client_with_company.post("/companies/C_TEST/brands", json={
                "brand_id": f"BRAND_{i}",
                "brand_name": f"브랜드 {i}",
            })
        resp = client_with_company.get("/companies/C_TEST/brands")
        assert resp.status_code == 200
        assert len(resp.json()["data"]) == 3

    def test_list_brands_company_not_found_returns_404(self, client: TestClient):
        resp = client.get("/companies/GHOST/brands")
        assert resp.status_code == 404

    def test_brands_scoped_to_company(self, client: TestClient):
        """Brands from company A should not appear in company B's list."""
        client.post("/companies", json={"company_id": "CO_A", "company_name": "A"})
        client.post("/companies", json={"company_id": "CO_B", "company_name": "B"})
        client.post("/companies/CO_A/brands", json={"brand_id": "BA", "brand_name": "A의 브랜드"})
        client.post("/companies/CO_B/brands", json={"brand_id": "BB", "brand_name": "B의 브랜드"})
        resp = client.get("/companies/CO_A/brands")
        brands = resp.json()["data"]
        assert len(brands) == 1
        assert brands[0]["brand_id"] == "BA"


class TestBrandGetById:
    def test_get_existing(self, client_with_company: TestClient):
        client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B_GET",
            "brand_name": "조회 브랜드",
        })
        resp = client_with_company.get("/brands/B_GET")
        assert resp.status_code == 200
        assert resp.json()["data"]["brand_id"] == "B_GET"

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/brands/GHOST_BRAND")
        assert resp.status_code == 404


class TestBrandUpdate:
    def test_update_brand_name(self, client_with_company: TestClient):
        client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B_UPD",
            "brand_name": "원래 브랜드명",
        })
        resp = client_with_company.put("/brands/B_UPD", json={"brand_name": "새 브랜드명"})
        assert resp.status_code == 200
        assert resp.json()["data"]["brand_name"] == "새 브랜드명"

    def test_update_industry_type(self, client_with_company: TestClient):
        client_with_company.post("/companies/C_TEST/brands", json={
            "brand_id": "B_IND",
            "brand_name": "인더스트리 변경",
            "industry_type": "coffee",
        })
        resp = client_with_company.put("/brands/B_IND", json={"industry_type": "meat"})
        assert resp.status_code == 200
        assert resp.json()["data"]["industry_type"] == "meat"

    def test_update_nonexistent_returns_404(self, client: TestClient):
        resp = client.put("/brands/GHOST", json={"brand_name": "없는 것"})
        assert resp.status_code == 404
