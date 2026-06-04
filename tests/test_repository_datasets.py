"""Phase 4-B tests for the DatasetRepository layer.

Validates both backends (JSON and PostgreSQL/SQLite) using the same test
suite through parametrization.

Test coverage:
- Protocol conformance (isinstance check)
- register: new dataset is persisted
- register: SHA-256 deduplication returns existing record
- get_by_id: returns record for known ID, None for unknown
- list_all: returns records in insertion order (oldest first)
- Factory: get_dataset_repository() returns correct implementation per STORAGE_BACKEND

The PostgreSQL backend is tested against an in-memory SQLite database
(``sqlite:///:memory:``) so no real PostgreSQL instance is required.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from src.config.settings import get_settings
from src.datasets.profiler import DatasetProfile
from src.datasets.registry import DatasetRecord
from src.repositories.dataset_repo import DatasetRepository
from src.repositories.json.dataset_json_repo import DatasetJsonRepository
from src.repositories.postgres.dataset_pg_repo import DatasetPgRepository

# ─── Helpers ─────────────────────────────────────────────────────────────────

def _make_csv(tmp_path: Path, name: str = "test.csv", rows: int = 5) -> Path:
    """Write a deterministic CSV file and return its path."""
    path = tmp_path / name
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["store_id", "sales", "target"])
        for i in range(rows):
            writer.writerow([f"S{i:04d}", 1000 * (i + 1), i % 2])
    return path


def _make_profile(row_count: int = 5, column_count: int = 3) -> DatasetProfile:
    return DatasetProfile(
        row_count=row_count,
        column_count=column_count,
        column_names=["store_id", "sales", "target"],
        numeric_columns=["sales", "target"],
        categorical_columns=["store_id"],
        datetime_columns=[],
        missing_summary={"sales": 0.0},
        schema_json={"store_id": "object", "sales": "int64", "target": "int64"},
        columns={},
    )


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def json_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> DatasetJsonRepository:
    """JSON repo backed by a fresh tmp_path metadata dir."""
    metadata_dir = tmp_path / "metadata"
    metadata_dir.mkdir()
    (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    get_settings.cache_clear()
    return DatasetJsonRepository()


@pytest.fixture
def pg_repo() -> DatasetPgRepository:
    """PG repo backed by an in-memory SQLite database (no PostgreSQL needed)."""
    return DatasetPgRepository(sync_url="sqlite:///:memory:")


# ─── Parametrize both backends ────────────────────────────────────────────────

@pytest.fixture(params=["json", "postgres"])
def repo(request, json_repo, pg_repo):
    """Yield one of the two concrete Repository implementations."""
    if request.param == "json":
        return json_repo
    return pg_repo


# ─────────────────────────────────────────────────────────────────────────────
# 1. Protocol conformance
# ─────────────────────────────────────────────────────────────────────────────


class TestProtocolConformance:
    def test_json_repo_satisfies_protocol(self, json_repo):
        assert isinstance(json_repo, DatasetRepository)

    def test_pg_repo_satisfies_protocol(self, pg_repo):
        assert isinstance(pg_repo, DatasetRepository)


# ─────────────────────────────────────────────────────────────────────────────
# 2. register — new dataset
# ─────────────────────────────────────────────────────────────────────────────


class TestRegister:
    def test_register_returns_dataset_record(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        profile = _make_profile()

        record = repo.register(csv_path, "test_ds", profile)

        assert isinstance(record, DatasetRecord)
        assert record.dataset_id.startswith("ds_")
        assert record.dataset_name == "test_ds"
        assert record.source_type == "csv"
        assert record.row_count == profile.row_count
        assert record.column_count == profile.column_count
        assert record.file_hash != ""
        assert len(record.file_hash) == 64  # SHA-256 hex

    def test_register_populates_schema_json(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        profile = _make_profile()

        record = repo.register(csv_path, "schema_ds", profile)

        assert isinstance(record.schema_json, dict)
        assert "store_id" in record.schema_json

    def test_register_populates_missing_summary(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        profile = _make_profile()

        record = repo.register(csv_path, "missing_ds", profile)

        assert isinstance(record.missing_summary, dict)

    def test_register_created_at_is_string(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        record = repo.register(csv_path, "ts_ds", _make_profile())

        # created_at must be a non-empty ISO 8601 string
        assert isinstance(record.created_at, str)
        assert len(record.created_at) > 10


# ─────────────────────────────────────────────────────────────────────────────
# 3. register — SHA-256 deduplication
# ─────────────────────────────────────────────────────────────────────────────


class TestRegisterDedup:
    def test_duplicate_file_returns_original_record(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        profile = _make_profile()

        first = repo.register(csv_path, "original_name", profile)
        second = repo.register(csv_path, "different_name", profile)

        # Same dataset_id means dedup fired
        assert first.dataset_id == second.dataset_id

    def test_duplicate_does_not_create_new_record(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        profile = _make_profile()

        repo.register(csv_path, "ds_a", profile)
        repo.register(csv_path, "ds_b", profile)  # same file content

        all_records = repo.list_all()
        assert len(all_records) == 1

    def test_different_content_creates_new_record(self, repo, tmp_path):
        csv_a = _make_csv(tmp_path, "a.csv", rows=5)
        csv_b = _make_csv(tmp_path, "b.csv", rows=10)
        profile = _make_profile()

        repo.register(csv_a, "ds_a", profile)
        repo.register(csv_b, "ds_b", profile)

        assert len(repo.list_all()) == 2


# ─────────────────────────────────────────────────────────────────────────────
# 4. get_by_id
# ─────────────────────────────────────────────────────────────────────────────


class TestGetById:
    def test_get_existing_record(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        created = repo.register(csv_path, "lookup_ds", _make_profile())

        found = repo.get_by_id(created.dataset_id)

        assert found is not None
        assert found.dataset_id == created.dataset_id
        assert found.dataset_name == created.dataset_name

    def test_get_nonexistent_returns_none(self, repo):
        result = repo.get_by_id("ds_99991231_9999")
        assert result is None

    def test_get_returns_dataset_record_instance(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        created = repo.register(csv_path, "type_check_ds", _make_profile())

        found = repo.get_by_id(created.dataset_id)

        assert isinstance(found, DatasetRecord)


# ─────────────────────────────────────────────────────────────────────────────
# 5. list_all
# ─────────────────────────────────────────────────────────────────────────────


class TestListAll:
    def test_empty_list_when_no_records(self, repo):
        assert repo.list_all() == []

    def test_list_returns_all_records(self, repo, tmp_path):
        for i in range(3):
            csv_path = _make_csv(tmp_path, f"f{i}.csv", rows=i + 3)
            repo.register(csv_path, f"ds_{i}", _make_profile(row_count=i + 3))

        records = repo.list_all()
        assert len(records) == 3

    def test_list_returns_list_of_dataset_records(self, repo, tmp_path):
        csv_path = _make_csv(tmp_path)
        repo.register(csv_path, "typed_ds", _make_profile())

        records = repo.list_all()
        assert all(isinstance(r, DatasetRecord) for r in records)

    def test_list_oldest_first(self, repo, tmp_path):
        """Records are returned in ascending dataset_id order."""
        for i in range(3):
            csv_path = _make_csv(tmp_path, f"g{i}.csv", rows=i + 3)
            repo.register(csv_path, f"grp_{i}", _make_profile(row_count=i + 3))

        records = repo.list_all()
        ids = [r.dataset_id for r in records]
        assert ids == sorted(ids)


# ─────────────────────────────────────────────────────────────────────────────
# 6. Factory function
# ─────────────────────────────────────────────────────────────────────────────


class TestFactory:
    def test_factory_returns_json_repo_by_default(self, tmp_path, monkeypatch):
        metadata_dir = tmp_path / "metadata"
        metadata_dir.mkdir()
        (metadata_dir / "datasets.json").write_text("[]", encoding="utf-8")
        monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
        monkeypatch.setenv("STORAGE_BACKEND", "json")
        get_settings.cache_clear()

        from src.repositories import get_dataset_repository

        repo = get_dataset_repository()
        assert isinstance(repo, DatasetJsonRepository)

    def test_factory_returns_pg_repo_for_postgres_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        monkeypatch.setenv("SYNC_DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()

        from src.repositories import get_dataset_repository

        repo = get_dataset_repository()
        assert isinstance(repo, DatasetPgRepository)

    def test_factory_raises_for_unknown_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "s3")
        get_settings.cache_clear()

        from src.repositories import get_dataset_repository

        with pytest.raises(ValueError, match="Unknown STORAGE_BACKEND"):
            get_dataset_repository()

    def test_factory_sync_url_override_for_postgres(self, monkeypatch):
        """Custom sync_url passed to factory bypasses Settings.SYNC_DATABASE_URL."""
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        get_settings.cache_clear()

        from src.repositories import get_dataset_repository

        repo = get_dataset_repository(sync_url="sqlite:///:memory:")
        assert isinstance(repo, DatasetPgRepository)
