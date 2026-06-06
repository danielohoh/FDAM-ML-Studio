# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 6-C tests for the ModelType API (GET/POST/PUT /model-types).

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


class TestModelTypeCreate:
    def test_create_success(self, client: TestClient):
        resp = client.post("/model-types", json={
            "model_type_code": "sales_drop_prediction",
            "model_type_name": "매출 하락 예측",
            "description": "다음 달 매출 하락 여부를 예측한다.",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["model_type_code"] == "sales_drop_prediction"
        assert data["data"]["model_type_name"] == "매출 하락 예측"
        assert data["data"]["description"] == "다음 달 매출 하락 여부를 예측한다."

    def test_create_without_description(self, client: TestClient):
        resp = client.post("/model-types", json={
            "model_type_code": "qscv_risk",
            "model_type_name": "QSCV 리스크 예측",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["description"] is None

    def test_create_duplicate_returns_409(self, client: TestClient):
        client.post("/model-types", json={
            "model_type_code": "procurement_risk",
            "model_type_name": "사입 리스크 예측",
        })
        resp = client.post("/model-types", json={
            "model_type_code": "procurement_risk",
            "model_type_name": "중복 코드",
        })
        assert resp.status_code == 409

    def test_create_invalid_code_pattern_returns_422(self, client: TestClient):
        """model_type_code must be snake_case (no uppercase, no starting digit)."""
        resp = client.post("/model-types", json={
            "model_type_code": "SalesDrop",  # camelCase — invalid
            "model_type_name": "잘못된 코드",
        })
        assert resp.status_code == 422

    def test_create_code_starting_with_digit_returns_422(self, client: TestClient):
        resp = client.post("/model-types", json={
            "model_type_code": "1_invalid",
            "model_type_name": "숫자 시작 — 유효하지 않음",
        })
        assert resp.status_code == 422

    def test_create_missing_required_returns_422(self, client: TestClient):
        resp = client.post("/model-types", json={"model_type_name": "이름만"})
        assert resp.status_code == 422

    def test_create_all_seven_seed_types(self, client: TestClient):
        """All seven planned model types can be created."""
        seed_types = [
            ("sales_drop_prediction", "매출 하락 예측"),
            ("sales_forecast",        "매출 예측"),
            ("procurement_risk",      "사입 리스크 예측"),
            ("qscv_risk",             "QSCV 리스크 예측"),
            ("closure_risk",          "폐점 리스크 예측"),
            ("lead_conversion",       "계약 전환 가능성 예측"),
            ("open_delay",            "오픈 지연 예측"),
        ]
        for code, name in seed_types:
            resp = client.post("/model-types", json={
                "model_type_code": code,
                "model_type_name": name,
            })
            assert resp.status_code == 201, f"Failed for code={code}: {resp.json()}"


class TestModelTypeList:
    def test_list_empty(self, client: TestClient):
        resp = client.get("/model-types")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_sorted_alphabetically(self, client: TestClient):
        for code, name in [("qscv_risk", "Q"), ("closure_risk", "C"), ("sales_drop_prediction", "S")]:
            client.post("/model-types", json={"model_type_code": code, "model_type_name": name})
        resp = client.get("/model-types")
        codes = [m["model_type_code"] for m in resp.json()["data"]]
        assert codes == sorted(codes)


class TestModelTypeGet:
    def test_get_existing(self, client: TestClient):
        client.post("/model-types", json={
            "model_type_code": "sales_forecast",
            "model_type_name": "매출 예측",
        })
        resp = client.get("/model-types/sales_forecast")
        assert resp.status_code == 200
        assert resp.json()["data"]["model_type_code"] == "sales_forecast"

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/model-types/does_not_exist")
        assert resp.status_code == 404
        assert resp.json()["success"] is False


class TestModelTypeUpdate:
    def test_update_name(self, client: TestClient):
        client.post("/model-types", json={
            "model_type_code": "closure_risk",
            "model_type_name": "원래 이름",
        })
        resp = client.put("/model-types/closure_risk", json={"model_type_name": "폐점 리스크 예측"})
        assert resp.status_code == 200
        assert resp.json()["data"]["model_type_name"] == "폐점 리스크 예측"

    def test_update_description(self, client: TestClient):
        client.post("/model-types", json={
            "model_type_code": "lead_conversion",
            "model_type_name": "계약 전환",
        })
        resp = client.put("/model-types/lead_conversion", json={
            "description": "계약 전환 가능성을 예측합니다."
        })
        assert resp.status_code == 200
        assert resp.json()["data"]["description"] == "계약 전환 가능성을 예측합니다."

    def test_update_nonexistent_returns_404(self, client: TestClient):
        resp = client.put("/model-types/ghost", json={"model_type_name": "없는 것"})
        assert resp.status_code == 404
