"""Phase 4-E tests for the PredictionLogRepository layer.

Validates both backends (JSON/JSONL and PostgreSQL/SQLite) using the same test
suite through parametrization.

Test coverage:
- Protocol conformance (isinstance check)
- append: entry is persisted
- append: original input is NOT stored (only input_hash)
- list_all: empty when no entries
- list_all: returns all entries
- list_all: newest_first ordering
- list_all: oldest_first ordering
- list_all: limit parameter
- get_by_request_id: returns entry for known request_id
- get_by_request_id: returns None for unknown request_id
- log_prediction integration: request_id returned, entry retrievable
- log_prediction integration: input not stored (only hash)
- Factory: get_prediction_log_repository() returns correct implementation

The PostgreSQL backend is tested against an in-memory SQLite database
(``sqlite:///:memory:``) so no real PostgreSQL instance is required.
"""
from __future__ import annotations

import pytest

from src.config.settings import get_settings
from src.repositories.json.prediction_log_json_repo import PredictionLogJsonRepository
from src.repositories.postgres.prediction_log_pg_repo import PredictionLogPgRepository
from src.repositories.prediction_log_repo import PredictionLogRepository
from src.serving.prediction_logger import PredictionLogEntry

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
    (metadata_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
    get_settings.cache_clear()
    return PredictionLogJsonRepository()


@pytest.fixture
def pg_repo():
    """PG repo backed by an in-memory SQLite database (no PostgreSQL needed)."""
    return PredictionLogPgRepository(sync_url="sqlite:///:memory:")


@pytest.fixture(params=["json", "postgres"])
def repo(request, json_repo, pg_repo):
    """Yield one of the two concrete Repository implementations."""
    return json_repo if request.param == "json" else pg_repo


# ─── Helpers ─────────────────────────────────────────────────────────────────


def _make_entry(
    request_id: str = "req_20260605_100000_000001",
    model_name: str = "test_clf",
    version: str = "v1",
    prediction: int = 1,
    probability: float | None = 0.85,
    score: float | None = None,
    caller: str = "api",
    latency_ms: float = 23.5,
) -> PredictionLogEntry:
    """Build a minimal PredictionLogEntry for testing."""
    return PredictionLogEntry(
        request_id=request_id,
        model_name=model_name,
        version=version,
        input_hash="a1b2c3d4e5f6a7b8",  # 16-char SHA-256[:16] — NOT the real input
        prediction=prediction,
        probability=probability,
        score=score,
        predicted_at="2026-06-05T10:00:00+09:00",
        caller=caller,
        latency_ms=latency_ms,
    )


def _append(repo, **kwargs) -> PredictionLogEntry:
    """Helper: build and append a PredictionLogEntry; return the entry."""
    entry = _make_entry(**kwargs)
    repo.append(entry)
    return entry


# ─────────────────────────────────────────────────────────────────────────────
# 1. Protocol conformance
# ─────────────────────────────────────────────────────────────────────────────


class TestProtocolConformance:
    def test_json_satisfies_protocol(self, json_repo):
        assert isinstance(json_repo, PredictionLogRepository)

    def test_pg_satisfies_protocol(self, pg_repo):
        assert isinstance(pg_repo, PredictionLogRepository)


# ─────────────────────────────────────────────────────────────────────────────
# 2. append
# ─────────────────────────────────────────────────────────────────────────────


class TestAppend:
    def test_appended_entry_is_retrievable(self, repo):
        entry = _append(repo)
        found = repo.get_by_request_id(entry.request_id)
        assert found is not None
        assert found.request_id == entry.request_id

    def test_stores_input_hash_not_raw_input(self, repo):
        """Only input_hash (16 chars) is stored — original input never persisted."""
        entry = _make_entry(request_id="req_hash_test")
        entry.input_hash = "a1b2c3d4e5f6a7b8"  # 16-char hash
        repo.append(entry)
        found = repo.get_by_request_id("req_hash_test")
        assert found is not None
        assert found.input_hash == "a1b2c3d4e5f6a7b8"
        assert len(found.input_hash) == 16  # only the hash, not the full input

    def test_model_name_persisted(self, repo):
        _append(repo, request_id="req_name_test", model_name="my_model")
        found = repo.get_by_request_id("req_name_test")
        assert found is not None
        assert found.model_name == "my_model"

    def test_version_persisted(self, repo):
        _append(repo, request_id="req_ver_test", version="v3")
        found = repo.get_by_request_id("req_ver_test")
        assert found is not None
        assert found.version == "v3"

    def test_prediction_int_persisted(self, repo):
        _append(repo, request_id="req_int_pred", prediction=1)
        found = repo.get_by_request_id("req_int_pred")
        assert found is not None
        # May come back as int or float; check numeric equality
        assert int(found.prediction) == 1

    def test_prediction_float_persisted(self, repo):
        """Regression prediction (float) round-trips correctly."""
        _append(repo, request_id="req_float_pred", prediction=1234.5678, probability=None)
        found = repo.get_by_request_id("req_float_pred")
        assert found is not None
        assert abs(float(found.prediction) - 1234.5678) < 1e-4

    def test_probability_persisted(self, repo):
        _append(repo, request_id="req_prob_test", probability=0.75)
        found = repo.get_by_request_id("req_prob_test")
        assert found is not None
        assert found.probability is not None
        assert abs(found.probability - 0.75) < 1e-4

    def test_probability_none_preserved(self, repo):
        _append(repo, request_id="req_prob_none", probability=None)
        found = repo.get_by_request_id("req_prob_none")
        assert found is not None
        assert found.probability is None

    def test_score_persisted(self, repo):
        _append(repo, request_id="req_score_test", score=-0.543, probability=None)
        found = repo.get_by_request_id("req_score_test")
        assert found is not None
        assert found.score is not None
        assert abs(found.score - (-0.543)) < 1e-4

    def test_caller_persisted(self, repo):
        _append(repo, request_id="req_caller_test", caller="cli")
        found = repo.get_by_request_id("req_caller_test")
        assert found is not None
        assert found.caller == "cli"

    def test_latency_persisted(self, repo):
        _append(repo, request_id="req_latency_test", latency_ms=42.5)
        found = repo.get_by_request_id("req_latency_test")
        assert found is not None
        assert abs(found.latency_ms - 42.5) < 1e-2

    def test_anomaly_negative_prediction_persisted(self, repo):
        """Anomaly label -1 must round-trip as an int-compatible value."""
        _append(repo, request_id="req_anomaly", prediction=-1, probability=None, score=-0.3)
        found = repo.get_by_request_id("req_anomaly")
        assert found is not None
        assert int(found.prediction) == -1


# ─────────────────────────────────────────────────────────────────────────────
# 3. list_all
# ─────────────────────────────────────────────────────────────────────────────


class TestListAll:
    def test_empty_when_no_entries(self, repo):
        assert repo.list_all() == []

    def test_returns_all_entries(self, repo):
        for i in range(3):
            _append(repo, request_id=f"req_{i:06d}")
        assert len(repo.list_all()) == 3

    def test_returns_prediction_log_entry_instances(self, repo):
        _append(repo)
        entries = repo.list_all()
        assert all(isinstance(e, PredictionLogEntry) for e in entries)

    def test_newest_first_default(self, repo):
        """list_all() defaults to newest-first (descending request_id)."""
        for i in range(3):
            _append(repo, request_id=f"req_20260605_10000{i}_000001")
        ids = [e.request_id for e in repo.list_all(newest_first=True)]
        assert ids == sorted(ids, reverse=True)

    def test_oldest_first(self, repo):
        """list_all(newest_first=False) returns entries in ascending order."""
        for i in range(3):
            _append(repo, request_id=f"req_20260605_10000{i}_000001")
        ids = [e.request_id for e in repo.list_all(newest_first=False)]
        assert ids == sorted(ids)

    def test_limit_parameter(self, repo):
        """limit=2 returns at most 2 entries."""
        for i in range(5):
            _append(repo, request_id=f"req_limit_{i:06d}")
        result = repo.list_all(limit=2)
        assert len(result) == 2

    def test_limit_larger_than_total_returns_all(self, repo):
        for i in range(3):
            _append(repo, request_id=f"req_over_{i:06d}")
        result = repo.list_all(limit=100)
        assert len(result) == 3

    def test_limit_none_returns_all(self, repo):
        for i in range(4):
            _append(repo, request_id=f"req_none_{i:06d}")
        result = repo.list_all(limit=None)
        assert len(result) == 4


# ─────────────────────────────────────────────────────────────────────────────
# 4. get_by_request_id
# ─────────────────────────────────────────────────────────────────────────────


class TestGetByRequestId:
    def test_returns_entry_for_known_id(self, repo):
        _append(repo, request_id="req_known_001")
        found = repo.get_by_request_id("req_known_001")
        assert found is not None
        assert found.request_id == "req_known_001"

    def test_returns_none_for_unknown_id(self, repo):
        assert repo.get_by_request_id("req_does_not_exist") is None

    def test_returns_correct_entry_among_many(self, repo):
        for i in range(5):
            _append(repo, request_id=f"req_many_{i:06d}", model_name=f"model_{i}")
        found = repo.get_by_request_id("req_many_000003")
        assert found is not None
        assert found.model_name == "model_3"

    def test_returns_prediction_log_entry_type(self, repo):
        _append(repo, request_id="req_type_check")
        found = repo.get_by_request_id("req_type_check")
        assert isinstance(found, PredictionLogEntry)


# ─────────────────────────────────────────────────────────────────────────────
# 5. log_prediction integration
# ─────────────────────────────────────────────────────────────────────────────


class TestLogPredictionIntegration:
    """Test the log_prediction() function against each backend.

    These tests verify that prediction_logger.log_prediction() correctly
    delegates to the repository layer.
    """

    def test_log_prediction_returns_request_id(self, repo):
        """log_prediction() returns a non-empty request_id string."""
        from unittest.mock import patch

        from src.serving.prediction_logger import log_prediction

        # Patch the factory in src.repositories (where log_prediction imports it from)
        with patch("src.repositories.get_prediction_log_repository", return_value=repo):
            rid = log_prediction(
                model_name="clf",
                version="v1",
                input_data={"feature_a": 1.0, "feature_b": "cat"},
                prediction=0,
                probability=0.3,
            )

        assert rid.startswith("req_")
        assert len(rid) > 10

    def test_log_prediction_does_not_store_raw_input(self, repo):
        """log_prediction() stores only the hash, never the raw input dict."""
        from unittest.mock import patch

        from src.serving.prediction_logger import log_prediction

        raw_input = {"store_id": "S0001", "sales_30d": 54570756, "secret": "pii_data"}

        with patch("src.repositories.get_prediction_log_repository", return_value=repo):
            rid = log_prediction(
                model_name="clf",
                version="v1",
                input_data=raw_input,
                prediction=1,
            )

        found = repo.get_by_request_id(rid)
        assert found is not None
        # The hash must be 16 chars (SHA-256[:16])
        assert len(found.input_hash) == 16
        # None of the raw input values must appear in the stored hash
        assert "S0001" not in found.input_hash
        assert "pii_data" not in found.input_hash

    def test_log_prediction_entry_retrievable(self, repo):
        """Entry appended via log_prediction() is retrievable by request_id."""
        from unittest.mock import patch

        from src.serving.prediction_logger import log_prediction

        with patch("src.repositories.get_prediction_log_repository", return_value=repo):
            rid = log_prediction(
                model_name="reg_model",
                version="v2",
                input_data={"x": 1},
                prediction=9876.54,
                latency_ms=10.5,
                caller="cli",
            )

        found = repo.get_by_request_id(rid)
        assert found is not None
        assert found.model_name == "reg_model"
        assert found.version == "v2"
        assert found.caller == "cli"
        assert abs(found.latency_ms - 10.5) < 0.1


# ─────────────────────────────────────────────────────────────────────────────
# 6. Factory
# ─────────────────────────────────────────────────────────────────────────────


class TestFactory:
    def test_factory_returns_json_repo_by_default(self, tmp_path, monkeypatch):
        metadata_dir = tmp_path / "metadata"
        metadata_dir.mkdir()
        (metadata_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")
        monkeypatch.setenv("METADATA_DIR", str(metadata_dir))
        monkeypatch.setenv("STORAGE_BACKEND", "json")
        get_settings.cache_clear()

        from src.repositories import get_prediction_log_repository

        repo = get_prediction_log_repository()
        assert isinstance(repo, PredictionLogJsonRepository)

    def test_factory_returns_pg_repo_for_postgres_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        monkeypatch.setenv("SYNC_DATABASE_URL", "sqlite:///:memory:")
        get_settings.cache_clear()

        from src.repositories import get_prediction_log_repository

        repo = get_prediction_log_repository()
        assert isinstance(repo, PredictionLogPgRepository)

    def test_factory_raises_for_unknown_backend(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "redis")
        get_settings.cache_clear()

        from src.repositories import get_prediction_log_repository

        with pytest.raises(ValueError, match="Unknown STORAGE_BACKEND"):
            get_prediction_log_repository()

    def test_factory_sync_url_override(self, monkeypatch):
        monkeypatch.setenv("STORAGE_BACKEND", "postgres")
        get_settings.cache_clear()

        from src.repositories import get_prediction_log_repository

        repo = get_prediction_log_repository(sync_url="sqlite:///:memory:")
        assert isinstance(repo, PredictionLogPgRepository)
