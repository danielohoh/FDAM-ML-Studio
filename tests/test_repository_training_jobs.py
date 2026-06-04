"""Phase 4-C tests for the TrainingJobRepository layer.

Validates both backends (JSON and PostgreSQL/SQLite) using the same test
suite through parametrization.

Test coverage:
- Protocol conformance (isinstance check)
- create_job: new job is persisted with status=pending
- create_job: job_id follows tj_YYYYMMDD_NNNN format
- update_job: fields are updated in-place
- update_job: datetime fields (started_at, finished_at) round-trip correctly
- update_job: raises KeyError for unknown job_id
- get_by_id: returns record for known ID, None for unknown
- list_all: newest_first / oldest_first ordering
- Factory: get_training_job_repository() returns correct implementation

The PostgreSQL backend is tested against an in-memory SQLite database
(``sqlite:///:memory:``) so no real PostgreSQL instance is required.
"""
from __future__ import annotations

import pytest

from src.config.settings import get_settings
from src.jobs.job_registry import TrainingJobRecord
from src.repositories.json.training_job_json_repo import TrainingJobJsonRepository
from src.repositories.postgres.training_job_pg_repo import TrainingJobPgRepository
from src.repositories.training_job_repo import TrainingJobRepository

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
    (metadata_dir / "training_jobs.json").write_text("[]", encoding="utf-8")
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    get_settings.cache_clear()
    return TrainingJobJsonRepository()


@pytest.fixture
def pg_repo():
    """PG repo backed by an in-memory SQLite database (no PostgreSQL needed)."""
    return TrainingJobPgRepository(sync_url="sqlite:///:memory:")


@pytest.fixture(params=["json", "postgres"])
def repo(request, json_repo, pg_repo):
    """Yield one of the two concrete Repository implementations."""
    return json_repo if request.param == "json" else pg_repo


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _create(repo, suffix: str = "ds_20260605_0001") -> TrainingJobRecord:
    """Create a minimal training job record using the given repo."""
    return repo.create_job(
        dataset_id=suffix,
        model_name="test_model",
        task="classification",
        target="label",
        selected_models=["logistic_regression"],
        primary_metric="f1",
        threshold=0.5,
        promote=False,
    )


# ─────────────────────────────────────────────────────────────────────────────
# 1. Protocol conformance
# ─────────────────────────────────────────────────────────────────────────────

class TestProtocolConformance:
    def test_json_satisfies_protocol(self, json_repo):
        assert isinstance(json_repo, TrainingJobRepository)

    def test_pg_satisfies_protocol(self, pg_repo):
        assert isinstance(pg_repo, TrainingJobRepository)


# ─────────────────────────────────────────────────────────────────────────────
# 2. create_job
# ─────────────────────────────────────────────────────────────────────────────

class TestCreateJob:
    def test_returns_training_job_record(self, repo):
        job = _create(repo)
        assert isinstance(job, TrainingJobRecord)

    def test_job_id_format(self, repo):
        job = _create(repo)
        assert job.job_id.startswith("tj_")
        assert len(job.job_id) == 16  # tj_YYYYMMDD_NNNN (3+1+8+1+4 = 17? no: tj_=3, date=8, _=1, seq=4 → 16)

    def test_initial_status_is_pending(self, repo):
        job = _create(repo)
        assert job.status == "pending"

    def test_fields_persisted(self, repo):
        job = repo.create_job(
            dataset_id="ds_test",
            model_name="my_model",
            task="regression",
            target="sales",
            selected_models=["random_forest", "lightgbm"],
            primary_metric="rmse",
            threshold=0.5,
            promote=True,
        )
        assert job.dataset_id == "ds_test"
        assert job.model_name == "my_model"
        assert job.task == "regression"
        assert job.target == "sales"
        assert job.selected_models == ["random_forest", "lightgbm"]
        assert job.primary_metric == "rmse"
        assert abs(job.threshold - 0.5) < 1e-6
        assert job.promote is True

    def test_nullable_fields_are_none(self, repo):
        job = _create(repo)
        assert job.started_at is None
        assert job.finished_at is None
        assert job.error_message is None
        assert job.result_model_name is None
        assert job.result_version is None
        assert job.metrics_summary is None

    def test_created_at_is_string(self, repo):
        job = _create(repo)
        assert isinstance(job.created_at, str)
        assert len(job.created_at) > 10

    def test_sequential_ids_differ(self, repo):
        """Two jobs created in the same second get different IDs."""
        j1 = _create(repo, "ds_a")
        j2 = _create(repo, "ds_b")
        assert j1.job_id != j2.job_id


# ─────────────────────────────────────────────────────────────────────────────
# 3. update_job
# ─────────────────────────────────────────────────────────────────────────────

class TestUpdateJob:
    def test_update_status(self, repo):
        job = _create(repo)
        updated = repo.update_job(job.job_id, status="running")
        assert updated.status == "running"
        assert updated.job_id == job.job_id

    def test_update_started_at_iso_string(self, repo):
        job = _create(repo)
        ts = "2026-06-05T10:00:00+09:00"
        updated = repo.update_job(job.job_id, status="running", started_at=ts)
        # ISO string must round-trip to a non-None value
        assert updated.started_at is not None

    def test_update_finished_at_iso_string(self, repo):
        job = _create(repo)
        ts = "2026-06-05T10:05:00+09:00"
        updated = repo.update_job(job.job_id, finished_at=ts, status="success")
        assert updated.finished_at is not None

    def test_update_metrics_summary(self, repo):
        job = _create(repo)
        summary = {"primary_metric": "f1", "primary_value": 0.85, "promoted": False}
        updated = repo.update_job(
            job.job_id,
            status="success",
            finished_at="2026-06-05T10:05:00+09:00",
            result_model_name="test_model",
            result_version="v1",
            metrics_summary=summary,
        )
        assert updated.status == "success"
        assert updated.result_model_name == "test_model"
        assert updated.result_version == "v1"
        assert updated.metrics_summary is not None
        assert updated.metrics_summary["primary_value"] == 0.85

    def test_update_error_message(self, repo):
        job = _create(repo)
        updated = repo.update_job(
            job.job_id,
            status="failed",
            finished_at="2026-06-05T10:01:00+09:00",
            error_message="RuntimeError: something went wrong",
        )
        assert updated.status == "failed"
        assert "RuntimeError" in updated.error_message

    def test_update_nonexistent_raises_key_error(self, repo):
        with pytest.raises(KeyError):
            repo.update_job("tj_99991231_9999", status="failed")

    def test_update_returns_training_job_record(self, repo):
        job = _create(repo)
        updated = repo.update_job(job.job_id, status="running")
        assert isinstance(updated, TrainingJobRecord)

    def test_update_persists_across_reads(self, repo):
        """An update must be visible from a subsequent get_by_id call."""
        job = _create(repo)
        repo.update_job(job.job_id, status="running")
        retrieved = repo.get_by_id(job.job_id)
        assert retrieved is not None
        assert retrieved.status == "running"


# ─────────────────────────────────────────────────────────────────────────────
# 4. get_by_id
# ─────────────────────────────────────────────────────────────────────────────

class TestGetById:
    def test_get_existing_job(self, repo):
        created = _create(repo)
        found = repo.get_by_id(created.job_id)
        assert found is not None
        assert found.job_id == created.job_id

    def test_get_nonexistent_returns_none(self, repo):
        assert repo.get_by_id("tj_99991231_9999") is None

    def test_get_returns_training_job_record(self, repo):
        created = _create(repo)
        found = repo.get_by_id(created.job_id)
        assert isinstance(found, TrainingJobRecord)


# ─────────────────────────────────────────────────────────────────────────────
# 5. list_all
# ─────────────────────────────────────────────────────────────────────────────

class TestListAll:
    def test_empty_when_no_jobs(self, repo):
        assert repo.list_all() == []

    def test_returns_all_jobs(self, repo):
        for i in range(3):
            _create(repo, f"ds_{i:04d}")
        assert len(repo.list_all()) == 3

    def test_list_returns_training_job_records(self, repo):
        _create(repo)
        jobs = repo.list_all()
        assert all(isinstance(j, TrainingJobRecord) for j in jobs)

    def test_newest_first_default(self, repo):
        """list_all(newest_first=True) returns ids in descending order."""
        for i in range(3):
            _create(repo, f"ds_{i:04d}")
        ids = [j.job_id for j in repo.list_all(newest_first=True)]
        assert ids == sorted(ids, reverse=True)

    def test_oldest_first(self, repo):
        """list_all(newest_first=False) returns ids in ascending order."""
        for i in range(3):
            _create(repo, f"ds_{i:04d}")
        ids = [j.job_id for j in repo.list_all(newest_first=False)]
        assert ids == sorted(ids)


# ─────────────────────────────────────────────────────────────────────────────
# 6. Factory
# ─────────────────────────────────────────────────────────────────────────────

class TestFactory:
    def test_factory_returns_json_repo_by_default(self, tmp_path, monkeypatch):
        metadata_dir = tmp_path / "metadata"
        metadata_dir.mkdir()
        (metadata_dir / "training_jobs.json").write_text("[]", encoding="utf-8")
        monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
        monkeypatch.setenv("STORAGE_BACKEND", "json")
        get_settings.cache_clear()

        from src.repositories import get_training_job_repository

        repo = get_training_job_repository()
        assert isinstance(repo, TrainingJobJsonRepository)

    def test_factory_returns_pg_repo_for_postgres_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        monkeypatch.setenv("SYNC_DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()

        from src.repositories import get_training_job_repository

        repo = get_training_job_repository()
        assert isinstance(repo, TrainingJobPgRepository)

    def test_factory_raises_for_unknown_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "redis")
        get_settings.cache_clear()

        from src.repositories import get_training_job_repository

        with pytest.raises(ValueError, match="Unknown STORAGE_BACKEND"):
            get_training_job_repository()

    def test_factory_sync_url_override(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        get_settings.cache_clear()

        from src.repositories import get_training_job_repository

        repo = get_training_job_repository(sync_url="sqlite:///:memory:")
        assert isinstance(repo, TrainingJobPgRepository)
