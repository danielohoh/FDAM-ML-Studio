"""Phase 4-D tests for the ModelVersionRepository layer.

Validates both backends (JSON and PostgreSQL/SQLite) using the same test
suite through parametrization.

Test coverage:
- Protocol conformance (isinstance check)
- save: new record is persisted with correct fields
- get_by_name_version: returns record for known pair, None for unknown
- list_all: returns all records (oldest first)
- list_by_name: returns only records for the given model_name
- promote_to_production: sets status=production for target
- promote_to_production: demotes prior production to staging
- promote_to_production: only ONE production per model_name
- promote_to_production: raises ValueError for unknown (model_name, version)
- archive: sets status=archived
- archive: raises ValueError for unknown (model_name, version)
- archive: does NOT prevent re-promoting an archived model
- Factory: get_model_version_repository() returns correct implementation

The PostgreSQL backend is tested against an in-memory SQLite database
(``sqlite:///:memory:``) so no real PostgreSQL instance is required.
"""
from __future__ import annotations

import pytest

from src.config.constants import (
    STATUS_ARCHIVED,
    STATUS_EXPERIMENT,
    STATUS_PRODUCTION,
    STATUS_STAGING,
)
from src.config.settings import get_settings
from src.registry.model_registry import ModelRecord
from src.repositories.json.model_version_json_repo import ModelVersionJsonRepository
from src.repositories.model_version_repo import ModelVersionRepository
from src.repositories.postgres.model_version_pg_repo import ModelVersionPgRepository

# ─── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def json_repo(tmp_path, monkeypatch):
    """JSON repo backed by a fresh tmp_path metadata dir."""
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    (metadata_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    get_settings.cache_clear()
    return ModelVersionJsonRepository()


@pytest.fixture
def pg_repo():
    """PG repo backed by an in-memory SQLite database (no PostgreSQL needed)."""
    return ModelVersionPgRepository(sync_url="sqlite:///:memory:")


@pytest.fixture(params=["json", "postgres"])
def repo(request, json_repo, pg_repo):
    """Yield one of the two concrete Repository implementations."""
    return json_repo if request.param == "json" else pg_repo


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _make_record(
    model_name: str = "test_clf",
    version: str = "v1",
    status: str = STATUS_EXPERIMENT,
    algorithm: str = "random_forest",
    task: str = "classification",
    primary_metric: str = "f1",
    primary_value: float = 0.80,
) -> ModelRecord:
    """Build a minimal ModelRecord for testing."""
    return ModelRecord(
        model_name=model_name,
        version=version,
        task=task,
        algorithm=algorithm,
        status=status,
        model_dir=f"/tmp/models/{model_name}/{version}",
        primary_metric=primary_metric,
        primary_value=primary_value,
        created_at="2026-06-05T10:00:00+09:00",
        metrics={"f1": primary_value, "accuracy": 0.85},
        feature_schema={
            "numeric_features": ["a", "b"],
            "categorical_features": ["c"],
            "exclude_columns": [],
            "feature_names": ["a", "b", "c"],
        },
    )


def _save(repo, **kwargs) -> ModelRecord:
    """Helper: build and save a ModelRecord."""
    record = _make_record(**kwargs)
    return repo.save(record)


# ─────────────────────────────────────────────────────────────────────────────
# 1. Protocol conformance
# ─────────────────────────────────────────────────────────────────────────────


class TestProtocolConformance:
    def test_json_satisfies_protocol(self, json_repo):
        assert isinstance(json_repo, ModelVersionRepository)

    def test_pg_satisfies_protocol(self, pg_repo):
        assert isinstance(pg_repo, ModelVersionRepository)


# ─────────────────────────────────────────────────────────────────────────────
# 2. save
# ─────────────────────────────────────────────────────────────────────────────


class TestSave:
    def test_returns_model_record(self, repo):
        result = _save(repo)
        assert isinstance(result, ModelRecord)

    def test_fields_persisted(self, repo):
        result = _save(
            repo,
            model_name="sales_model",
            version="v1",
            algorithm="lightgbm",
            task="classification",
            primary_metric="f1",
            primary_value=0.85,
        )
        assert result.model_name == "sales_model"
        assert result.version == "v1"
        assert result.algorithm == "lightgbm"
        assert result.task == "classification"
        assert result.primary_metric == "f1"
        assert abs(result.primary_value - 0.85) < 1e-6

    def test_status_preserved(self, repo):
        result = _save(repo, status=STATUS_EXPERIMENT)
        assert result.status == STATUS_EXPERIMENT

    def test_metrics_persisted(self, repo):
        result = _save(repo)
        assert "f1" in result.metrics

    def test_feature_schema_persisted(self, repo):
        result = _save(repo)
        assert "numeric_features" in result.feature_schema

    def test_visible_after_save(self, repo):
        """A saved record must be retrievable immediately."""
        _save(repo, model_name="visible_test", version="v1")
        found = repo.get_by_name_version("visible_test", "v1")
        assert found is not None
        assert found.model_name == "visible_test"


# ─────────────────────────────────────────────────────────────────────────────
# 3. get_by_name_version
# ─────────────────────────────────────────────────────────────────────────────


class TestGetByNameVersion:
    def test_returns_record_for_known_pair(self, repo):
        _save(repo, model_name="clf", version="v1")
        found = repo.get_by_name_version("clf", "v1")
        assert found is not None
        assert found.model_name == "clf"
        assert found.version == "v1"

    def test_returns_none_for_unknown_name(self, repo):
        assert repo.get_by_name_version("nonexistent", "v1") is None

    def test_returns_none_for_unknown_version(self, repo):
        _save(repo, model_name="clf", version="v1")
        assert repo.get_by_name_version("clf", "v99") is None

    def test_returns_model_record_type(self, repo):
        _save(repo, model_name="reg", version="v1")
        found = repo.get_by_name_version("reg", "v1")
        assert isinstance(found, ModelRecord)

    def test_multiple_versions_independent(self, repo):
        _save(repo, model_name="multi", version="v1", primary_value=0.70)
        _save(repo, model_name="multi", version="v2", primary_value=0.85)
        v1 = repo.get_by_name_version("multi", "v1")
        v2 = repo.get_by_name_version("multi", "v2")
        assert v1 is not None and abs(v1.primary_value - 0.70) < 1e-6
        assert v2 is not None and abs(v2.primary_value - 0.85) < 1e-6


# ─────────────────────────────────────────────────────────────────────────────
# 4. list_all
# ─────────────────────────────────────────────────────────────────────────────


class TestListAll:
    def test_empty_when_no_records(self, repo):
        assert repo.list_all() == []

    def test_returns_all_records(self, repo):
        _save(repo, model_name="m1", version="v1")
        _save(repo, model_name="m2", version="v1")
        _save(repo, model_name="m1", version="v2")
        assert len(repo.list_all()) == 3

    def test_returns_model_record_instances(self, repo):
        _save(repo)
        records = repo.list_all()
        assert all(isinstance(r, ModelRecord) for r in records)

    def test_includes_multiple_models(self, repo):
        _save(repo, model_name="clf", version="v1")
        _save(repo, model_name="reg", version="v1", task="regression")
        names = {r.model_name for r in repo.list_all()}
        assert "clf" in names
        assert "reg" in names


# ─────────────────────────────────────────────────────────────────────────────
# 5. list_by_name
# ─────────────────────────────────────────────────────────────────────────────


class TestListByName:
    def test_empty_for_unknown_model(self, repo):
        assert repo.list_by_name("unknown") == []

    def test_returns_only_matching_records(self, repo):
        _save(repo, model_name="target", version="v1")
        _save(repo, model_name="other", version="v1")
        _save(repo, model_name="target", version="v2")
        results = repo.list_by_name("target")
        assert len(results) == 2
        assert all(r.model_name == "target" for r in results)

    def test_versions_ordered_ascending(self, repo):
        _save(repo, model_name="ordered", version="v1")
        _save(repo, model_name="ordered", version="v2")
        _save(repo, model_name="ordered", version="v3")
        versions = [r.version for r in repo.list_by_name("ordered")]
        assert versions == ["v1", "v2", "v3"]

    def test_returns_model_record_instances(self, repo):
        _save(repo, model_name="typed")
        results = repo.list_by_name("typed")
        assert all(isinstance(r, ModelRecord) for r in results)


# ─────────────────────────────────────────────────────────────────────────────
# 6. promote_to_production
# ─────────────────────────────────────────────────────────────────────────────


class TestPromoteToProduction:
    def test_sets_status_production(self, repo):
        _save(repo, model_name="promo", version="v1")
        result = repo.promote_to_production("promo", "v1")
        assert result.status == STATUS_PRODUCTION

    def test_returns_model_record(self, repo):
        _save(repo, model_name="promo2", version="v1")
        result = repo.promote_to_production("promo2", "v1")
        assert isinstance(result, ModelRecord)

    def test_persists_promotion(self, repo):
        """Promotion must be visible from a subsequent get_by_name_version."""
        _save(repo, model_name="persist", version="v1")
        repo.promote_to_production("persist", "v1")
        found = repo.get_by_name_version("persist", "v1")
        assert found is not None
        assert found.status == STATUS_PRODUCTION

    def test_demotes_prior_production_to_staging(self, repo):
        """Promoting v2 must demote v1 from production to staging."""
        _save(repo, model_name="demote", version="v1")
        _save(repo, model_name="demote", version="v2")
        repo.promote_to_production("demote", "v1")
        repo.promote_to_production("demote", "v2")

        v1 = repo.get_by_name_version("demote", "v1")
        v2 = repo.get_by_name_version("demote", "v2")
        assert v1 is not None and v1.status == STATUS_STAGING
        assert v2 is not None and v2.status == STATUS_PRODUCTION

    def test_only_one_production_per_model(self, repo):
        """After any promotion, exactly one version of that model is production."""
        for ver in ["v1", "v2", "v3"]:
            _save(repo, model_name="unique", version=ver)
        repo.promote_to_production("unique", "v1")
        repo.promote_to_production("unique", "v3")

        all_versions = repo.list_by_name("unique")
        production_count = sum(1 for r in all_versions if r.status == STATUS_PRODUCTION)
        assert production_count == 1

    def test_production_is_correct_version(self, repo):
        """The specifically promoted version must be the one in production."""
        for ver in ["v1", "v2", "v3"]:
            _save(repo, model_name="correct", version=ver)
        repo.promote_to_production("correct", "v3")

        prod_versions = [
            r for r in repo.list_by_name("correct") if r.status == STATUS_PRODUCTION
        ]
        assert len(prod_versions) == 1
        assert prod_versions[0].version == "v3"

    def test_does_not_affect_other_models(self, repo):
        """Promoting a version must not affect records of a different model."""
        _save(repo, model_name="model_a", version="v1")
        _save(repo, model_name="model_b", version="v1")
        repo.promote_to_production("model_a", "v1")

        b_v1 = repo.get_by_name_version("model_b", "v1")
        assert b_v1 is not None
        assert b_v1.status != STATUS_PRODUCTION

    def test_raises_value_error_for_unknown_pair(self, repo):
        with pytest.raises(ValueError, match="not found"):
            repo.promote_to_production("ghost_model", "v99")

    def test_re_promote_same_version_is_idempotent(self, repo):
        """Promoting an already-production version again must succeed."""
        _save(repo, model_name="idempotent", version="v1")
        repo.promote_to_production("idempotent", "v1")
        result = repo.promote_to_production("idempotent", "v1")
        assert result.status == STATUS_PRODUCTION


# ─────────────────────────────────────────────────────────────────────────────
# 7. archive
# ─────────────────────────────────────────────────────────────────────────────


class TestArchive:
    def test_sets_status_archived(self, repo):
        _save(repo, model_name="arch", version="v1")
        result = repo.archive("arch", "v1")
        assert result.status == STATUS_ARCHIVED

    def test_returns_model_record(self, repo):
        _save(repo, model_name="arch2", version="v1")
        result = repo.archive("arch2", "v1")
        assert isinstance(result, ModelRecord)

    def test_persists_archive(self, repo):
        """Archive must be visible from a subsequent get_by_name_version."""
        _save(repo, model_name="arch3", version="v1")
        repo.archive("arch3", "v1")
        found = repo.get_by_name_version("arch3", "v1")
        assert found is not None
        assert found.status == STATUS_ARCHIVED

    def test_raises_value_error_for_unknown_pair(self, repo):
        with pytest.raises(ValueError, match="not found"):
            repo.archive("ghost", "v99")

    def test_archive_does_not_affect_other_versions(self, repo):
        """Archiving v1 must not change the status of v2."""
        _save(repo, model_name="arch4", version="v1")
        _save(repo, model_name="arch4", version="v2")
        repo.archive("arch4", "v1")
        v2 = repo.get_by_name_version("arch4", "v2")
        assert v2 is not None
        assert v2.status != STATUS_ARCHIVED

    def test_archived_version_can_be_promoted(self, repo):
        """An archived version must still be promotable to production."""
        _save(repo, model_name="arch5", version="v1")
        repo.archive("arch5", "v1")
        result = repo.promote_to_production("arch5", "v1")
        assert result.status == STATUS_PRODUCTION

    def test_archive_is_idempotent(self, repo):
        """Archiving an already-archived version must succeed without error."""
        _save(repo, model_name="arch6", version="v1")
        repo.archive("arch6", "v1")
        result = repo.archive("arch6", "v1")
        assert result.status == STATUS_ARCHIVED

    def test_production_model_archive_policy_enforced_at_api_layer(self, repo):
        """The repository itself does NOT block archiving a production model.
        The 'cannot archive production' rule is enforced in the API router layer.
        This test confirms the repository archives regardless of status.
        """
        _save(repo, model_name="prod_arch", version="v1")
        repo.promote_to_production("prod_arch", "v1")
        # Repository has no policy — it archives the production version.
        result = repo.archive("prod_arch", "v1")
        assert result.status == STATUS_ARCHIVED


# ─────────────────────────────────────────────────────────────────────────────
# 8. Factory
# ─────────────────────────────────────────────────────────────────────────────


class TestFactory:
    def test_factory_returns_json_repo_by_default(self, tmp_path, monkeypatch):
        metadata_dir = tmp_path / "metadata"
        metadata_dir.mkdir()
        (metadata_dir / "model_registry.json").write_text("[]", encoding="utf-8")
        monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
        monkeypatch.setenv("STORAGE_BACKEND", "json")
        get_settings.cache_clear()

        from src.repositories import get_model_version_repository

        repo = get_model_version_repository()
        assert isinstance(repo, ModelVersionJsonRepository)

    def test_factory_returns_pg_repo_for_postgres_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        monkeypatch.setenv("SYNC_DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()

        from src.repositories import get_model_version_repository

        repo = get_model_version_repository()
        assert isinstance(repo, ModelVersionPgRepository)

    def test_factory_raises_for_unknown_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "redis")
        get_settings.cache_clear()

        from src.repositories import get_model_version_repository

        with pytest.raises(ValueError, match="Unknown STORAGE_BACKEND"):
            get_model_version_repository()

    def test_factory_sync_url_override(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        get_settings.cache_clear()

        from src.repositories import get_model_version_repository

        repo = get_model_version_repository(sync_url="sqlite:///:memory:")
        assert isinstance(repo, ModelVersionPgRepository)
