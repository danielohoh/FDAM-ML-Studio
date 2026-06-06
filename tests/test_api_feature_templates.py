# pyright: reportAny=false, reportMissingParameterType=false, reportUnknownArgumentType=false, reportUnknownMemberType=false, reportUnknownParameterType=false, reportUnknownVariableType=false, reportUnusedCallResult=false, reportUnusedFunction=false, reportUnusedParameter=false
"""Phase 6-D tests for the Feature Template API.

Covers:
  Template CRUD:  GET/POST/PUT/DELETE /feature-templates
  Items CRUD:     GET/POST/PUT/DELETE /feature-templates/{id}/items
  Mappings CRUD:  GET/POST/PUT/DELETE /feature-templates/{id}/mappings
  Auto-map:       POST /feature-templates/{id}/auto-map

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


# ── Helpers ───────────────────────────────────────────────────────────────────


def _make_template(client: TestClient, template_id: str = "tmpl_test",
                   task: str = "classification") -> dict:
    """Create a template and return the response JSON."""
    resp = client.post("/feature-templates", json={
        "template_id": template_id,
        "template_name": "테스트 템플릿",
        "task": task,
        "model_type_code": "sales_drop_prediction",
        "target_column": "sales_drop_next_month",
        "scope_type": "global",
    })
    assert resp.status_code == 201, resp.json()
    return resp.json()


def _add_item(client: TestClient, template_id: str, feature_name: str,
              required: bool = False, sort_order: int = 0) -> dict:
    resp = client.post(f"/feature-templates/{template_id}/items", json={
        "feature_name": feature_name,
        "feature_type": "numeric",
        "required_yn": required,
        "sort_order": sort_order,
    })
    assert resp.status_code == 201, resp.json()
    return resp.json()


# ─── Template CRUD ────────────────────────────────────────────────────────────


class TestFeatureTemplateCreate:
    def test_create_success(self, client: TestClient):
        resp = client.post("/feature-templates", json={
            "template_id": "tmpl_sales_v1",
            "template_name": "매출 하락 예측 템플릿",
            "task": "classification",
            "model_type_code": "sales_drop_prediction",
            "target_column": "sales_drop_next_month",
            "scope_type": "global",
            "description": "매출 하락 여부를 예측하는 템플릿",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["template_id"] == "tmpl_sales_v1"
        assert data["data"]["task"] == "classification"
        assert data["data"]["model_type_code"] == "sales_drop_prediction"
        assert data["data"]["scope_type"] == "global"

    def test_create_anomaly_without_target(self, client: TestClient):
        resp = client.post("/feature-templates", json={
            "template_id": "tmpl_anomaly",
            "template_name": "이상 탐지 템플릿",
            "task": "anomaly",
            "scope_type": "global",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["target_column"] is None

    def test_create_with_company_scope(self, client: TestClient):
        resp = client.post("/feature-templates", json={
            "template_id": "tmpl_company_scope",
            "template_name": "회사 전용 템플릿",
            "task": "classification",
            "scope_type": "company",
            "company_id": "C001",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["company_id"] == "C001"
        assert resp.json()["data"]["scope_type"] == "company"

    def test_create_duplicate_returns_409(self, client: TestClient):
        _make_template(client, "tmpl_dup")
        resp = client.post("/feature-templates", json={
            "template_id": "tmpl_dup",
            "template_name": "중복",
            "task": "classification",
        })
        assert resp.status_code == 409

    def test_create_missing_required_returns_422(self, client: TestClient):
        resp = client.post("/feature-templates", json={
            "template_name": "이름만",
            # missing template_id and task
        })
        assert resp.status_code == 422

    def test_create_three_sample_templates(self, client: TestClient):
        """Sample templates from the spec can all be created."""
        templates = [
            ("tmpl_sales_drop", "매출 하락 예측 템플릿", "classification",
             "sales_drop_prediction", "sales_drop_next_month"),
            ("tmpl_procurement", "사입 리스크 탐지 템플릿", "anomaly",
             "procurement_risk", None),
            ("tmpl_qscv", "QSCV 리스크 예측 템플릿", "classification",
             "qscv_risk", "qscv_risk_label"),
        ]
        for tmpl_id, name, task, type_code, target in templates:
            resp = client.post("/feature-templates", json={
                "template_id": tmpl_id,
                "template_name": name,
                "task": task,
                "model_type_code": type_code,
                "target_column": target,
                "scope_type": "global",
            })
            assert resp.status_code == 201, f"Failed for {tmpl_id}: {resp.json()}"


class TestFeatureTemplateList:
    def test_list_empty(self, client: TestClient):
        resp = client.get("/feature-templates")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_multiple(self, client: TestClient):
        _make_template(client, "t1")
        _make_template(client, "t2")
        resp = client.get("/feature-templates")
        assert len(resp.json()["data"]) == 2

    def test_filter_by_model_type_code(self, client: TestClient):
        client.post("/feature-templates", json={
            "template_id": "t_sales",
            "template_name": "매출",
            "task": "classification",
            "model_type_code": "sales_drop_prediction",
        })
        client.post("/feature-templates", json={
            "template_id": "t_qscv",
            "template_name": "QSCV",
            "task": "classification",
            "model_type_code": "qscv_risk",
        })
        resp = client.get("/feature-templates?model_type_code=sales_drop_prediction")
        items = resp.json()["data"]
        assert len(items) == 1
        assert items[0]["template_id"] == "t_sales"

    def test_filter_by_scope_type(self, client: TestClient):
        client.post("/feature-templates", json={
            "template_id": "t_global",
            "template_name": "글로벌",
            "task": "classification",
            "scope_type": "global",
        })
        client.post("/feature-templates", json={
            "template_id": "t_brand",
            "template_name": "브랜드",
            "task": "classification",
            "scope_type": "brand",
            "brand_id": "B001",
        })
        resp = client.get("/feature-templates?scope_type=global")
        assert len(resp.json()["data"]) == 1
        assert resp.json()["data"][0]["template_id"] == "t_global"


class TestFeatureTemplateGet:
    def test_get_existing(self, client: TestClient):
        _make_template(client, "tmpl_get")
        resp = client.get("/feature-templates/tmpl_get")
        assert resp.status_code == 200
        assert resp.json()["data"]["template_id"] == "tmpl_get"

    def test_get_nonexistent_returns_404(self, client: TestClient):
        resp = client.get("/feature-templates/ghost")
        assert resp.status_code == 404


class TestFeatureTemplateUpdate:
    def test_update_name(self, client: TestClient):
        _make_template(client, "tmpl_upd")
        resp = client.put("/feature-templates/tmpl_upd", json={
            "template_name": "변경된 이름",
        })
        assert resp.status_code == 200
        assert resp.json()["data"]["template_name"] == "변경된 이름"

    def test_update_description(self, client: TestClient):
        _make_template(client, "tmpl_desc")
        resp = client.put("/feature-templates/tmpl_desc", json={
            "description": "설명 추가",
        })
        assert resp.status_code == 200
        assert resp.json()["data"]["description"] == "설명 추가"

    def test_update_nonexistent_returns_404(self, client: TestClient):
        resp = client.put("/feature-templates/ghost", json={"template_name": "없음"})
        assert resp.status_code == 404


class TestFeatureTemplateDelete:
    def test_delete_existing(self, client: TestClient):
        _make_template(client, "tmpl_del")
        resp = client.delete("/feature-templates/tmpl_del")
        assert resp.status_code == 200
        assert client.get("/feature-templates/tmpl_del").status_code == 404

    def test_delete_also_removes_items_and_mappings(self, client: TestClient):
        _make_template(client, "tmpl_cascade")
        _add_item(client, "tmpl_cascade", "sales_30d")
        client.post("/feature-templates/tmpl_cascade/mappings", json={
            "standard_feature_name": "sales_30d",
            "source_column_name": "monthly_sales",
        })
        client.delete("/feature-templates/tmpl_cascade")
        # Re-create to verify items and mappings are gone
        _make_template(client, "tmpl_cascade")
        assert client.get("/feature-templates/tmpl_cascade/items").json()["data"] == []
        assert client.get("/feature-templates/tmpl_cascade/mappings").json()["data"] == []

    def test_delete_nonexistent_returns_404(self, client: TestClient):
        resp = client.delete("/feature-templates/ghost")
        assert resp.status_code == 404


# ─── Feature Items ────────────────────────────────────────────────────────────


class TestFeatureItemCreate:
    def test_add_item_success(self, client: TestClient):
        _make_template(client)
        resp = client.post("/feature-templates/tmpl_test/items", json={
            "feature_name": "sales_30d",
            "feature_type": "numeric",
            "required_yn": True,
            "sort_order": 1,
        })
        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["feature_name"] == "sales_30d"
        assert data["required_yn"] is True
        assert data["sort_order"] == 1
        assert "id" in data

    def test_add_item_template_not_found_returns_404(self, client: TestClient):
        resp = client.post("/feature-templates/ghost/items", json={
            "feature_name": "x",
        })
        assert resp.status_code == 404

    def test_add_multiple_items(self, client: TestClient):
        _make_template(client)
        features = ["sales_30d", "sales_60d", "qscv_score", "cs_count", "delivery_ratio"]
        for i, feat in enumerate(features):
            client.post("/feature-templates/tmpl_test/items", json={
                "feature_name": feat,
                "required_yn": True,
                "sort_order": i,
            })
        resp = client.get("/feature-templates/tmpl_test/items")
        assert len(resp.json()["data"]) == 5


class TestFeatureItemList:
    def test_list_empty(self, client: TestClient):
        _make_template(client)
        resp = client.get("/feature-templates/tmpl_test/items")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_ordered_by_sort_order(self, client: TestClient):
        _make_template(client)
        _add_item(client, "tmpl_test", "z_feat", sort_order=10)
        _add_item(client, "tmpl_test", "a_feat", sort_order=1)
        resp = client.get("/feature-templates/tmpl_test/items")
        names = [i["feature_name"] for i in resp.json()["data"]]
        assert names == ["a_feat", "z_feat"]

    def test_list_template_not_found_returns_404(self, client: TestClient):
        resp = client.get("/feature-templates/ghost/items")
        assert resp.status_code == 404


class TestFeatureItemUpdate:
    def test_update_required_yn(self, client: TestClient):
        _make_template(client)
        item = _add_item(client, "tmpl_test", "feat_x", required=False)
        item_id = item["data"]["id"]
        resp = client.put(
            f"/feature-templates/tmpl_test/items/{item_id}",
            json={"required_yn": True},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["required_yn"] is True

    def test_update_nonexistent_item_returns_404(self, client: TestClient):
        _make_template(client)
        resp = client.put(
            "/feature-templates/tmpl_test/items/99999",
            json={"feature_name": "x"},
        )
        assert resp.status_code == 404


class TestFeatureItemDelete:
    def test_delete_item(self, client: TestClient):
        _make_template(client)
        item = _add_item(client, "tmpl_test", "to_delete")
        item_id = item["data"]["id"]
        resp = client.delete(f"/feature-templates/tmpl_test/items/{item_id}")
        assert resp.status_code == 200
        assert client.get("/feature-templates/tmpl_test/items").json()["data"] == []

    def test_delete_nonexistent_item_returns_404(self, client: TestClient):
        _make_template(client)
        resp = client.delete("/feature-templates/tmpl_test/items/99999")
        assert resp.status_code == 404


# ─── Column Mappings ──────────────────────────────────────────────────────────


class TestColumnMappingCreate:
    def test_create_mapping_success(self, client: TestClient):
        _make_template(client)
        resp = client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "sales_30d",
            "source_column_name": "monthly_revenue_30d",
        })
        assert resp.status_code == 201
        data = resp.json()["data"]
        assert data["standard_feature_name"] == "sales_30d"
        assert data["source_column_name"] == "monthly_revenue_30d"
        assert data["dataset_id"] is None
        assert "id" in data

    def test_create_mapping_with_dataset_id(self, client: TestClient):
        _make_template(client)
        resp = client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "qscv_score",
            "source_column_name": "total_qscv",
            "dataset_id": "ds_20260606_0001",
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["dataset_id"] == "ds_20260606_0001"

    def test_create_mapping_with_transform_rule(self, client: TestClient):
        _make_template(client)
        resp = client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "sales_30d",
            "source_column_name": "revenue_krw_30d",
            "transform_rule": {"op": "divide", "by": 1000},
        })
        assert resp.status_code == 201
        assert resp.json()["data"]["transform_rule"] == {"op": "divide", "by": 1000}

    def test_create_mapping_template_not_found_returns_404(self, client: TestClient):
        resp = client.post("/feature-templates/ghost/mappings", json={
            "standard_feature_name": "x",
            "source_column_name": "y",
        })
        assert resp.status_code == 404


class TestColumnMappingList:
    def test_list_empty(self, client: TestClient):
        _make_template(client)
        resp = client.get("/feature-templates/tmpl_test/mappings")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_list_multiple(self, client: TestClient):
        _make_template(client)
        for feat, col in [("sales_30d", "col_a"), ("qscv_score", "col_b")]:
            client.post("/feature-templates/tmpl_test/mappings", json={
                "standard_feature_name": feat,
                "source_column_name": col,
            })
        resp = client.get("/feature-templates/tmpl_test/mappings")
        assert len(resp.json()["data"]) == 2

    def test_filter_by_dataset_id(self, client: TestClient):
        _make_template(client)
        client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "feat_a",
            "source_column_name": "col_a",
            "dataset_id": "ds_001",
        })
        client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "feat_b",
            "source_column_name": "col_b",
            "dataset_id": "ds_002",
        })
        resp = client.get("/feature-templates/tmpl_test/mappings?dataset_id=ds_001")
        mappings = resp.json()["data"]
        assert len(mappings) == 1
        assert mappings[0]["standard_feature_name"] == "feat_a"


class TestColumnMappingUpdate:
    def test_update_source_column(self, client: TestClient):
        _make_template(client)
        create_resp = client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "sales_30d",
            "source_column_name": "old_col",
        })
        mapping_id = create_resp.json()["data"]["id"]
        resp = client.put(
            f"/feature-templates/tmpl_test/mappings/{mapping_id}",
            json={"source_column_name": "new_col"},
        )
        assert resp.status_code == 200
        assert resp.json()["data"]["source_column_name"] == "new_col"

    def test_update_nonexistent_mapping_returns_404(self, client: TestClient):
        _make_template(client)
        resp = client.put(
            "/feature-templates/tmpl_test/mappings/99999",
            json={"source_column_name": "x"},
        )
        assert resp.status_code == 404


class TestColumnMappingDelete:
    def test_delete_mapping(self, client: TestClient):
        _make_template(client)
        create_resp = client.post("/feature-templates/tmpl_test/mappings", json={
            "standard_feature_name": "feat",
            "source_column_name": "col",
        })
        mapping_id = create_resp.json()["data"]["id"]
        resp = client.delete(f"/feature-templates/tmpl_test/mappings/{mapping_id}")
        assert resp.status_code == 200
        assert client.get("/feature-templates/tmpl_test/mappings").json()["data"] == []

    def test_delete_nonexistent_mapping_returns_404(self, client: TestClient):
        _make_template(client)
        resp = client.delete("/feature-templates/tmpl_test/mappings/99999")
        assert resp.status_code == 404


# ─── Auto Map ─────────────────────────────────────────────────────────────────


class TestAutoMap:
    def _setup_template_with_items(self, client: TestClient) -> str:
        """Create a template with 4 items: 2 required, 2 optional."""
        _make_template(client, "tmpl_automap")
        _add_item(client, "tmpl_automap", "sales_30d", required=True, sort_order=1)
        _add_item(client, "tmpl_automap", "qscv_score", required=True, sort_order=2)
        _add_item(client, "tmpl_automap", "region", required=False, sort_order=3)
        _add_item(client, "tmpl_automap", "store_type", required=False, sort_order=4)
        return "tmpl_automap"

    def test_exact_match(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["sales_30d", "qscv_score", "region", "store_type"],
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["mappings_created"] == 4
        assert data["unmapped_required"] == []
        assert data["warnings"] == []

    def test_lowercase_match(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["Sales_30D", "QSCV_Score", "Region", "Store_Type"],
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["mappings_created"] == 4
        methods = {m["match_method"] for m in data["mapped"]}
        assert "lowercase" in methods or "exact" in methods

    def test_snake_case_match(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": [
                "Sales 30D",        # should match sales_30d via snake_case
                "qscv_score",       # exact
                "region",           # exact
                "store-type",       # should match store_type via snake_case
            ],
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["mappings_created"] == 4

    def test_unmapped_required_generates_warning(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["region", "store_type"],  # missing required: sales_30d, qscv_score
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "sales_30d" in data["unmapped_required"]
        assert "qscv_score" in data["unmapped_required"]
        assert len(data["warnings"]) == 2
        assert data["mappings_created"] == 2

    def test_unmapped_optional_no_warning(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["sales_30d", "qscv_score"],  # optional region/store_type missing
        })
        data = resp.json()["data"]
        assert "region" in data["unmapped_optional"]
        assert "store_type" in data["unmapped_optional"]
        assert data["unmapped_required"] == []
        assert data["warnings"] == []

    def test_auto_map_with_dataset_id(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["sales_30d", "qscv_score"],
            "dataset_id": "ds_20260606_0001",
        })
        assert resp.status_code == 200
        assert resp.json()["data"]["dataset_id"] == "ds_20260606_0001"
        # Verify mappings have the dataset_id
        mappings_resp = client.get(
            f"/feature-templates/{tmpl}/mappings?dataset_id=ds_20260606_0001"
        )
        assert len(mappings_resp.json()["data"]) == 2

    def test_auto_map_template_not_found_returns_404(self, client: TestClient):
        resp = client.post("/feature-templates/ghost/auto-map", json={
            "dataset_columns": ["col_a"],
        })
        assert resp.status_code == 404

    def test_auto_map_overwrite(self, client: TestClient):
        tmpl = self._setup_template_with_items(client)
        # First auto-map
        client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["sales_30d", "qscv_score"],
        })
        # Second auto-map with overwrite=True — should not create duplicates
        resp = client.post(f"/feature-templates/{tmpl}/auto-map", json={
            "dataset_columns": ["sales_30d", "qscv_score"],
            "overwrite": True,
        })
        assert resp.status_code == 200
        mappings = client.get(f"/feature-templates/{tmpl}/mappings").json()["data"]
        # Should have exactly 2 (overwritten)
        assert len(mappings) == 2


# ─── Regression: existing APIs unaffected ─────────────────────────────────────


class TestExistingApisUnaffected:
    def test_health_still_works(self, client: TestClient):
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_datasets_still_works(self, client: TestClient):
        resp = client.get("/datasets")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_models_still_works(self, client: TestClient):
        resp = client.get("/models")
        assert resp.status_code == 200
        assert resp.json()["data"] == []

    def test_workspaces_still_works(self, client: TestClient):
        resp = client.get("/workspaces")
        assert resp.status_code == 200
