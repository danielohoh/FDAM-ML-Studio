"""Phase 4-A / Phase 6-B: Database layer smoke tests.

Verifies that the SQLAlchemy ORM models and Alembic migration infrastructure
work correctly without a running PostgreSQL instance.  All tests use an
in-memory SQLite database (``sqlite+aiosqlite:///:memory:``).

Coverage:
- ORM model imports succeed (Phase 4 + Phase 6-B)
- Base.metadata contains exactly the expected twelve tables
- Tables can be created/dropped on SQLite in-memory
- All four original ORM models can be instantiated with expected field defaults
- Phase 6-B ORM models can be instantiated (workspace, company, brand, ...)
- Alembic migration files exist and are importable
- Settings exposes STORAGE_BACKEND and DATABASE_URL with correct defaults
"""
from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config.settings import get_settings

# ── Module under test ─────────────────────────────────────────────────────────
from src.db.base import Base, TimestampMixin
from src.db.models import (
    # Phase 6-B
    BrandORM,
    BrandRequiredItemORM,
    CompanyORM,
    # Phase 4
    DatasetORM,
    FeatureColumnMappingORM,
    FeatureTemplateItemORM,
    FeatureTemplateORM,
    ModelTypeORM,
    ModelVersionORM,
    PredictionLogORM,
    TrainingJobORM,
    WorkspaceORM,
)

# ── Helpers ───────────────────────────────────────────────────────────────────
_TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture()
async def async_engine():
    """Create a fresh in-memory SQLite engine and create all tables."""
    engine = create_async_engine(_TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture()
async def db_session(async_engine):
    """Yield an AsyncSession backed by the in-memory engine."""
    session_factory = async_sessionmaker(
        bind=async_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_factory() as session:
        yield session


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Import / structure tests (sync — no DB required)
# ═══════════════════════════════════════════════════════════════════════════════


class TestOrmImports:
    """ORM models and base classes import without errors."""

    def test_base_importable(self):
        assert Base is not None

    def test_timestamp_mixin_importable(self):
        assert TimestampMixin is not None

    # ── Phase 4 models ────────────────────────────────────────────────────
    def test_dataset_orm_importable(self):
        assert DatasetORM.__tablename__ == "datasets"

    def test_training_job_orm_importable(self):
        assert TrainingJobORM.__tablename__ == "training_jobs"

    def test_model_version_orm_importable(self):
        assert ModelVersionORM.__tablename__ == "model_versions"

    def test_prediction_log_orm_importable(self):
        assert PredictionLogORM.__tablename__ == "prediction_logs"

    # ── Phase 6-B models ──────────────────────────────────────────────────
    def test_workspace_orm_importable(self):
        assert WorkspaceORM.__tablename__ == "workspaces"

    def test_company_orm_importable(self):
        assert CompanyORM.__tablename__ == "companies"

    def test_brand_orm_importable(self):
        assert BrandORM.__tablename__ == "brands"

    def test_model_type_orm_importable(self):
        assert ModelTypeORM.__tablename__ == "model_types"

    def test_feature_template_orm_importable(self):
        assert FeatureTemplateORM.__tablename__ == "feature_templates"

    def test_feature_template_item_orm_importable(self):
        assert FeatureTemplateItemORM.__tablename__ == "feature_template_items"

    def test_feature_column_mapping_orm_importable(self):
        assert FeatureColumnMappingORM.__tablename__ == "feature_column_mappings"

    def test_brand_required_item_orm_importable(self):
        assert BrandRequiredItemORM.__tablename__ == "brand_required_items"

    def test_db_package_importable(self):
        """src.db.__init__ re-exports all public symbols."""
        import src.db as db_pkg

        assert hasattr(db_pkg, "Base")
        assert hasattr(db_pkg, "DatasetORM")
        assert hasattr(db_pkg, "TrainingJobORM")
        assert hasattr(db_pkg, "ModelVersionORM")
        assert hasattr(db_pkg, "PredictionLogORM")
        assert hasattr(db_pkg, "engine")
        assert hasattr(db_pkg, "AsyncSessionLocal")
        assert hasattr(db_pkg, "get_db_session")


class TestMetadata:
    """Base.metadata reflects all twelve ORM tables (Phase 4 + Phase 6-B)."""

    def test_expected_table_count(self):
        tables = set(Base.metadata.tables.keys())
        expected = {
            # Phase 4
            "datasets", "training_jobs", "model_versions", "prediction_logs",
            # Phase 6-B
            "workspaces", "companies", "brands", "model_types",
            "feature_templates", "feature_template_items",
            "feature_column_mappings", "brand_required_items",
        }
        assert expected == tables, f"Unexpected tables: {tables ^ expected}"

    def test_datasets_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["datasets"].columns}
        required = {
            # Phase 4 original columns
            "id", "dataset_id", "dataset_name", "source_type", "source_path",
            "original_filename", "file_hash", "row_count", "column_count",
            "schema_json", "missing_summary", "created_at", "created_by",
            # Phase 6-B additions
            "workspace_id", "company_id", "brand_id",
            "dataset_type", "model_type_code", "template_id",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_training_jobs_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["training_jobs"].columns}
        required = {
            # Phase 4 original columns
            "id", "job_id", "dataset_id", "model_name", "task", "target",
            "selected_models", "primary_metric", "threshold", "promote",
            "status", "created_at", "started_at", "finished_at",
            "error_message", "result_model_name", "result_version", "metrics_summary",
            # Phase 6-B additions
            "workspace_id", "company_id", "brand_id", "model_type_code", "template_id",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_model_versions_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["model_versions"].columns}
        required = {
            # Phase 4 original columns
            "id", "model_name", "version", "task", "algorithm", "status",
            "model_dir", "primary_metric", "primary_value", "metrics",
            "feature_schema", "created_at",
            # Phase 6-B additions
            "workspace_id", "company_id", "brand_id",
            "model_type_code", "template_id", "dataset_id",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_prediction_logs_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["prediction_logs"].columns}
        required = {
            # Phase 4 original columns
            "id", "request_id", "model_name", "version", "input_hash",
            "prediction", "probability", "score", "predicted_at", "caller", "latency_ms",
            # Phase 6-B additions
            "workspace_id", "company_id", "brand_id", "model_type_code",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    # ── Phase 6-B new tables ──────────────────────────────────────────────
    def test_workspaces_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["workspaces"].columns}
        required = {"id", "workspace_id", "workspace_name", "description", "created_at"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_companies_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["companies"].columns}
        required = {"id", "company_id", "workspace_id", "company_name",
                    "business_type", "created_at"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_brands_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["brands"].columns}
        required = {"id", "brand_id", "company_id", "workspace_id",
                    "brand_name", "industry_type", "created_at"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_model_types_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["model_types"].columns}
        required = {"id", "model_type_code", "model_type_name", "description", "created_at"}
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_feature_templates_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["feature_templates"].columns}
        required = {
            "id", "template_id", "model_type_code", "task", "target_column",
            "scope_type", "company_id", "brand_id", "template_name",
            "description", "created_at",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_feature_template_items_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["feature_template_items"].columns}
        required = {
            "id", "template_id", "feature_name", "feature_group", "feature_type",
            "required_yn", "default_value", "description", "sort_order", "created_at",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_feature_column_mappings_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["feature_column_mappings"].columns}
        required = {
            "id", "template_id", "dataset_id", "standard_feature_name",
            "source_column_name", "transform_rule", "created_at",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"

    def test_brand_required_items_columns_present(self):
        cols = {c.name for c in Base.metadata.tables["brand_required_items"].columns}
        required = {
            "id", "company_id", "brand_id", "item_code", "item_name",
            "item_role", "required_yn", "unit", "created_at",
        }
        assert required.issubset(cols), f"Missing columns: {required - cols}"


# ═══════════════════════════════════════════════════════════════════════════════
# 2. SQLite in-memory table creation tests (async)
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
class TestTableCreation:
    """All twelve tables can be created on SQLite in-memory and are inspectable."""

    async def _get_tables(self, engine) -> set[str]:
        async with engine.connect() as conn:
            return set(
                await conn.run_sync(
                    lambda sync_conn: inspect(sync_conn).get_table_names()
                )
            )

    # ── Phase 4 tables ────────────────────────────────────────────────────
    async def test_datasets_table_exists(self, async_engine):
        assert "datasets" in await self._get_tables(async_engine)

    async def test_training_jobs_table_exists(self, async_engine):
        assert "training_jobs" in await self._get_tables(async_engine)

    async def test_model_versions_table_exists(self, async_engine):
        assert "model_versions" in await self._get_tables(async_engine)

    async def test_prediction_logs_table_exists(self, async_engine):
        assert "prediction_logs" in await self._get_tables(async_engine)

    # ── Phase 6-B tables ──────────────────────────────────────────────────
    async def test_workspaces_table_exists(self, async_engine):
        assert "workspaces" in await self._get_tables(async_engine)

    async def test_companies_table_exists(self, async_engine):
        assert "companies" in await self._get_tables(async_engine)

    async def test_brands_table_exists(self, async_engine):
        assert "brands" in await self._get_tables(async_engine)

    async def test_model_types_table_exists(self, async_engine):
        assert "model_types" in await self._get_tables(async_engine)

    async def test_feature_templates_table_exists(self, async_engine):
        assert "feature_templates" in await self._get_tables(async_engine)

    async def test_feature_template_items_table_exists(self, async_engine):
        assert "feature_template_items" in await self._get_tables(async_engine)

    async def test_feature_column_mappings_table_exists(self, async_engine):
        assert "feature_column_mappings" in await self._get_tables(async_engine)

    async def test_brand_required_items_table_exists(self, async_engine):
        assert "brand_required_items" in await self._get_tables(async_engine)


# ═══════════════════════════════════════════════════════════════════════════════
# 3. ORM instance insert/select tests (async)
# ═══════════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
class TestOrmInsert:
    """ORM models can be inserted and retrieved from SQLite in-memory."""

    async def test_insert_dataset(self, db_session):
        row = DatasetORM(
            dataset_id="ds_20260604_0001",
            dataset_name="test_dataset",
            source_type="csv",
            source_path="data/raw/test.csv",
            original_filename="test.csv",
            file_hash="a" * 64,
            row_count=500,
            column_count=10,
            schema_json={"col_a": "int64", "col_b": "object"},
            missing_summary={"col_a": 0.0, "col_b": 0.02},
            created_by="test",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None
        assert row.dataset_id == "ds_20260604_0001"

    async def test_insert_model_version(self, db_session):
        row = ModelVersionORM(
            model_name="sales_drop_predictor",
            version="v1",
            task="classification",
            algorithm="lightgbm",
            status="experiment",
            model_dir="/app/models/sales_drop_predictor/v1",
            primary_metric="f1",
            primary_value=0.852,
            metrics={"f1": 0.852, "accuracy": 0.87},
            feature_schema={"numeric_features": ["sales_30d"], "categorical_features": []},
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None
        assert row.status == "experiment"

    async def test_insert_prediction_log(self, db_session):
        row = PredictionLogORM(
            request_id="req_20260604_120000_000001",
            model_name="sales_drop_predictor",
            version="v1",
            input_hash="a1b2c3d4e5f60001",
            prediction=1.0,
            probability=0.82,
            score=None,
            caller="test",
            latency_ms=23.5,
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_raw_sql_select_count(self, db_session):
        """Raw SQL works — confirms tables are created and accessible."""
        result = await db_session.execute(text("SELECT COUNT(*) FROM datasets"))
        count = result.scalar()
        assert isinstance(count, int)
        assert count >= 0

    # ── Phase 6-B insert tests ────────────────────────────────────────────
    async def test_insert_workspace(self, db_session):
        row = WorkspaceORM(
            workspace_id="default",
            workspace_name="기본 워크스페이스",
            description="Default workspace for pre-Phase-6 data.",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None
        assert row.workspace_id == "default"

    async def test_insert_company(self, db_session):
        row = CompanyORM(
            company_id="demo_company",
            workspace_id="default",
            company_name="데모 고객사",
            business_type="외식 프랜차이즈",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_brand(self, db_session):
        row = BrandORM(
            brand_id="demo_brand",
            company_id="demo_company",
            workspace_id="default",
            brand_name="데모 브랜드",
            industry_type="chicken",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_model_type(self, db_session):
        row = ModelTypeORM(
            model_type_code="sales_drop_prediction",
            model_type_name="매출 하락 예측",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_feature_template(self, db_session):
        row = FeatureTemplateORM(
            template_id="tmpl_sales_drop_global_v1",
            model_type_code="sales_drop_prediction",
            task="classification",
            target_column="sales_drop_next_month",
            scope_type="global",
            template_name="매출 하락 예측 템플릿",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_feature_template_item(self, db_session):
        row = FeatureTemplateItemORM(
            template_id="tmpl_sales_drop_global_v1",
            feature_name="sales_30d",
            feature_type="numeric",
            required_yn=True,
            sort_order=1,
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_feature_column_mapping(self, db_session):
        row = FeatureColumnMappingORM(
            template_id="tmpl_sales_drop_global_v1",
            standard_feature_name="sales_30d",
            source_column_name="monthly_revenue_30d",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_insert_brand_required_item(self, db_session):
        row = BrandRequiredItemORM(
            company_id="demo_company",
            brand_id="demo_brand",
            item_code="CHKN-001",
            item_name="닭고기",
            item_role="main_ingredient",
            required_yn=True,
            unit="kg",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.id is not None

    async def test_dataset_has_workspace_columns(self, db_session):
        """DatasetORM accepts Phase 6-B nullable context columns."""
        row = DatasetORM(
            dataset_id="ds_20260606_0001",
            dataset_name="phase6b_test",
            source_type="csv",
            source_path="data/raw/test.csv",
            original_filename="test.csv",
            file_hash="b" * 64,
            row_count=100,
            column_count=10,
            schema_json={},
            missing_summary={},
            created_by="test",
            workspace_id="default",
            company_id="demo_company",
            brand_id="demo_brand",
            model_type_code="sales_drop_prediction",
        )
        db_session.add(row)
        await db_session.flush()
        assert row.workspace_id == "default"
        assert row.company_id == "demo_company"


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Alembic migration file existence
# ═══════════════════════════════════════════════════════════════════════════════


class TestAlembicMigration:
    """Alembic migration infrastructure is properly set up."""

    def test_alembic_ini_exists(self):
        ini = Path("alembic.ini")
        assert ini.exists(), "alembic.ini not found at project root"

    def test_alembic_env_py_exists(self):
        env = Path("alembic/env.py")
        assert env.exists(), "alembic/env.py not found"

    def test_alembic_versions_dir_exists(self):
        versions = Path("alembic/versions")
        assert versions.is_dir(), "alembic/versions/ directory not found"

    def test_initial_migration_exists(self):
        versions = list(Path("alembic/versions").glob("*create_initial_tables.py"))
        assert len(versions) == 1, (
            f"Expected exactly 1 'create_initial_tables' migration, found {len(versions)}"
        )

    def test_phase6b_migration_exists(self):
        """Phase 6-B migration file must exist."""
        versions = list(Path("alembic/versions").glob("*phase6b*.py"))
        assert len(versions) == 1, (
            f"Expected exactly 1 Phase 6-B migration, found {len(versions)}"
        )

    def test_initial_migration_importable(self):
        """Migration file can be loaded and has upgrade/downgrade/revision symbols."""
        import importlib.util

        versions = list(Path("alembic/versions").glob("*create_initial_tables.py"))
        assert versions, "No create_initial_tables migration found"
        migration_path = versions[0]
        spec = importlib.util.spec_from_file_location("_migration_check", migration_path)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        assert hasattr(mod, "upgrade")
        assert hasattr(mod, "downgrade")
        assert hasattr(mod, "revision")
        assert hasattr(mod, "down_revision")

    def test_phase6b_migration_importable(self):
        """Phase 6-B migration file can be loaded and has correct symbols."""
        import importlib.util

        versions = list(Path("alembic/versions").glob("*phase6b*.py"))
        assert versions, "No Phase 6-B migration found"
        migration_path = versions[0]
        spec = importlib.util.spec_from_file_location("_migration_phase6b", migration_path)
        assert spec is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # type: ignore[union-attr]
        assert hasattr(mod, "upgrade")
        assert hasattr(mod, "downgrade")
        assert mod.revision == "a1b2c3d4e5f6"
        assert mod.down_revision == "84365ed6a786"


# ═══════════════════════════════════════════════════════════════════════════════
# 5. Settings validation
# ═══════════════════════════════════════════════════════════════════════════════


class TestSettings:
    """Settings correctly expose Phase 4 DB configuration."""

    def test_storage_backend_default_is_json(self):
        s = get_settings()
        # Default must be 'json' so Phase 1-3 behaviour is unchanged
        assert s.STORAGE_BACKEND == "json"

    def test_database_url_default_is_sqlite(self):
        s = get_settings()
        assert "sqlite" in s.DATABASE_URL

    def test_test_database_url_default_is_memory(self):
        s = get_settings()
        assert ":memory:" in s.TEST_DATABASE_URL

    def test_storage_backend_attribute_exists(self):
        s = get_settings()
        assert hasattr(s, "STORAGE_BACKEND")
        assert hasattr(s, "DATABASE_URL")
        assert hasattr(s, "TEST_DATABASE_URL")
