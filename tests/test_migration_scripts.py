"""Phase 4-F tests for the migration scripts.

Tests both ``scripts/migrate_json_to_postgres.py`` and
``scripts/export_postgres_to_json.py`` using temporary JSON/JSONL files and
an in-memory SQLite database.

Test coverage:
- dry-run: counts records without writing to DB
- datasets migration: insert, skip existing, report
- training_jobs migration: FK handling, insert, skip
- model_versions migration: insert, update status on re-run
- prediction_logs migration: insert from JSONL, skip existing
- idempotency: running migration twice produces same DB counts
- export_datasets: DB → datasets.json
- export_training_jobs: DB → training_jobs.json
- export_model_versions: DB → model_registry.json
- export_prediction_logs: DB → prediction_logs.jsonl
- round-trip: migrate → export → files match original
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

# ─── Fixtures ─────────────────────────────────────────────────────────────────

SQLITE_URL = "sqlite:///:memory:"


def _file_sqlite_url(tmp_path: Path) -> str:
    """File-based SQLite URL — required when two runners must share the same DB."""
    return f"sqlite:///{tmp_path / 'shared_test.db'}"


@pytest.fixture
def metadata_dir(tmp_path: Path) -> Path:
    """Temporary metadata directory with sample JSON/JSONL files."""
    meta = tmp_path / "metadata"
    meta.mkdir()

    # datasets.json
    (meta / "datasets.json").write_text(
        json.dumps([
            {
                "dataset_id": "ds_20260605_0001",
                "dataset_name": "test_clf",
                "source_type": "csv",
                "source_path": "data/raw/test.csv",
                "original_filename": "test.csv",
                "file_hash": "a" * 64,
                "row_count": 500,
                "column_count": 10,
                "schema_json": {"col_a": "int64", "col_b": "object"},
                "missing_summary": {"col_b": 0.02},
                "created_at": "2026-06-05T10:00:00+09:00",
                "created_by": "local_user",
            },
            {
                "dataset_id": "ds_20260605_0002",
                "dataset_name": "test_reg",
                "source_type": "csv",
                "source_path": "data/raw/test2.csv",
                "original_filename": "test2.csv",
                "file_hash": "b" * 64,
                "row_count": 400,
                "column_count": 12,
                "schema_json": {"x": "float64"},
                "missing_summary": {},
                "created_at": "2026-06-05T11:00:00+09:00",
                "created_by": "local_user",
            },
        ], indent=2),
        encoding="utf-8",
    )

    # training_jobs.json
    (meta / "training_jobs.json").write_text(
        json.dumps([
            {
                "job_id": "tj_20260605_0001",
                "dataset_id": "ds_20260605_0001",
                "model_name": "clf_model",
                "task": "classification",
                "target": "label",
                "selected_models": ["random_forest", "lightgbm"],
                "primary_metric": "f1",
                "threshold": 0.5,
                "promote": True,
                "status": "success",
                "created_at": "2026-06-05T10:05:00+09:00",
                "started_at": "2026-06-05T10:05:01+09:00",
                "finished_at": "2026-06-05T10:05:30+09:00",
                "error_message": None,
                "result_model_name": "clf_model",
                "result_version": "v1",
                "metrics_summary": {
                    "primary_metric": "f1",
                    "primary_value": 0.85,
                    "promoted": True,
                },
            },
        ], indent=2),
        encoding="utf-8",
    )

    # model_registry.json
    (meta / "model_registry.json").write_text(
        json.dumps([
            {
                "model_name": "clf_model",
                "version": "v1",
                "task": "classification",
                "algorithm": "lightgbm",
                "status": "production",
                "model_dir": "/tmp/models/clf_model/v1",
                "primary_metric": "f1",
                "primary_value": 0.85,
                "created_at": "2026-06-05T10:05:30+09:00",
                "metrics": {"f1": 0.85, "accuracy": 0.87},
                "feature_schema": {
                    "numeric_features": ["col_a"],
                    "categorical_features": ["col_b"],
                    "exclude_columns": [],
                    "feature_names": ["col_a", "col_b"],
                },
            },
            {
                "model_name": "clf_model",
                "version": "v2",
                "task": "classification",
                "algorithm": "random_forest",
                "status": "staging",
                "model_dir": "/tmp/models/clf_model/v2",
                "primary_metric": "f1",
                "primary_value": 0.80,
                "created_at": "2026-06-05T11:00:00+09:00",
                "metrics": {"f1": 0.80, "accuracy": 0.83},
                "feature_schema": {
                    "numeric_features": ["col_a"],
                    "categorical_features": ["col_b"],
                    "exclude_columns": [],
                    "feature_names": ["col_a", "col_b"],
                },
            },
        ], indent=2),
        encoding="utf-8",
    )

    # prediction_logs.jsonl
    lines = [
        {
            "request_id": "req_20260605_100000_000001",
            "model_name": "clf_model",
            "version": "v1",
            "input_hash": "a1b2c3d4e5f6a7b8",
            "prediction": 1,
            "probability": 0.85,
            "score": None,
            "predicted_at": "2026-06-05T10:00:00+09:00",
            "caller": "api",
            "latency_ms": 23.5,
        },
        {
            "request_id": "req_20260605_100001_000002",
            "model_name": "clf_model",
            "version": "v1",
            "input_hash": "b2c3d4e5f6a7b8c9",
            "prediction": 0,
            "probability": 0.3,
            "score": None,
            "predicted_at": "2026-06-05T10:00:01+09:00",
            "caller": "cli",
            "latency_ms": 18.0,
        },
    ]
    (meta / "prediction_logs.jsonl").write_text(
        "\n".join(json.dumps(ln) for ln in lines) + "\n",
        encoding="utf-8",
    )

    return meta


@pytest.fixture
def runner(metadata_dir: Path):
    """MigrationRunner with SQLite in-memory and full metadata_dir."""
    from scripts.migrate_json_to_postgres import MigrationRunner
    return MigrationRunner(
        sync_url=SQLITE_URL,
        metadata_dir=metadata_dir,
        dry_run=False,
        targets=("datasets", "training_jobs", "model_versions", "prediction_logs"),
    )


@pytest.fixture
def dry_runner(metadata_dir: Path):
    """MigrationRunner in dry-run mode."""
    from scripts.migrate_json_to_postgres import MigrationRunner
    return MigrationRunner(
        sync_url=SQLITE_URL,
        metadata_dir=metadata_dir,
        dry_run=True,
        targets=("datasets", "training_jobs", "model_versions", "prediction_logs"),
    )


# ─────────────────────────────────────────────────────────────────────────────
# 1. Dry Run
# ─────────────────────────────────────────────────────────────────────────────


class TestDryRun:
    def test_dry_run_counts_datasets(self, dry_runner):
        result = dry_runner.migrate_datasets()
        assert result.migrated == 2
        assert result.skipped == 0
        assert result.errors == 0

    def test_dry_run_counts_training_jobs(self, dry_runner):
        """In dry-run mode, FK check is skipped so all jobs are counted as migrated.
        This gives accurate counts of what *would* be migrated assuming datasets
        are migrated first (as required by the proper migration order).
        """
        result = dry_runner.migrate_training_jobs()
        # dry-run skips FK check → 1 job would be migrated
        assert result.migrated == 1
        assert result.skipped == 0

    def test_dry_run_does_not_write_to_db(self, dry_runner, metadata_dir):
        """dry-run must leave the DB completely empty."""
        from sqlalchemy import text
        dry_runner.migrate_datasets()
        with dry_runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM datasets")).scalar()
        assert count == 0

    def test_dry_run_counts_model_versions(self, dry_runner):
        result = dry_runner.migrate_model_versions()
        assert result.migrated == 2

    def test_dry_run_counts_prediction_logs(self, dry_runner):
        result = dry_runner.migrate_prediction_logs()
        assert result.migrated == 2

    def test_dry_run_full_run_report(self, metadata_dir):
        """Full dry-run via runner.run() returns a MigrationReport."""
        from scripts.migrate_json_to_postgres import MigrationRunner
        r = MigrationRunner(
            sync_url=SQLITE_URL,
            metadata_dir=metadata_dir,
            dry_run=True,
        )
        report = r.run()
        assert report.dry_run is True
        assert len(report.results) == 4


# ─────────────────────────────────────────────────────────────────────────────
# 2. Datasets Migration
# ─────────────────────────────────────────────────────────────────────────────


class TestDatasetsMigration:
    def test_inserts_all_datasets(self, runner):
        result = runner.migrate_datasets()
        assert result.migrated == 2
        assert result.errors == 0

    def test_datasets_visible_in_db(self, runner):
        from sqlalchemy import text
        runner.migrate_datasets()
        with runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM datasets")).scalar()
        assert count == 2

    def test_dataset_fields_correct(self, runner):
        from sqlalchemy import select

        from src.db.models.dataset import DatasetORM
        runner.migrate_datasets()
        session = runner._SessionLocal()
        try:
            row = session.execute(
                select(DatasetORM).where(DatasetORM.dataset_id == "ds_20260605_0001")
            ).scalar_one()
            assert row.dataset_name == "test_clf"
            assert row.row_count == 500
            assert row.column_count == 10
            assert row.file_hash == "a" * 64
        finally:
            session.close()

    def test_skip_duplicate_dataset(self, runner):
        runner.migrate_datasets()
        result2 = runner.migrate_datasets()
        assert result2.migrated == 0
        assert result2.skipped == 2

    def test_missing_json_file_returns_empty(self, tmp_path):
        from scripts.migrate_json_to_postgres import MigrationRunner
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()
        r = MigrationRunner(SQLITE_URL, empty_dir)
        result = r.migrate_datasets()
        assert result.migrated == 0
        assert result.errors == 0


# ─────────────────────────────────────────────────────────────────────────────
# 3. Training Jobs Migration
# ─────────────────────────────────────────────────────────────────────────────


class TestTrainingJobsMigration:
    def test_inserts_job_when_dataset_exists(self, runner):
        runner.migrate_datasets()  # populate datasets first
        result = runner.migrate_training_jobs()
        assert result.migrated == 1
        assert result.errors == 0

    def test_job_visible_in_db(self, runner):
        from sqlalchemy import text
        runner.migrate_datasets()
        runner.migrate_training_jobs()
        with runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM training_jobs")).scalar()
        assert count == 1

    def test_job_fields_correct(self, runner):
        from sqlalchemy import select

        from src.db.models.training_job import TrainingJobORM
        runner.migrate_datasets()
        runner.migrate_training_jobs()
        session = runner._SessionLocal()
        try:
            row = session.execute(
                select(TrainingJobORM).where(TrainingJobORM.job_id == "tj_20260605_0001")
            ).scalar_one()
            assert row.model_name == "clf_model"
            assert row.status == "success"
            assert row.result_version == "v1"
            assert row.started_at is not None
            assert row.finished_at is not None
        finally:
            session.close()

    def test_skips_job_when_dataset_missing(self, runner):
        """Jobs are skipped (not failed) when dataset_id is not in DB."""
        result = runner.migrate_training_jobs()  # datasets NOT migrated first
        assert result.skipped == 1
        assert result.migrated == 0

    def test_skip_duplicate_job(self, runner):
        runner.migrate_datasets()
        runner.migrate_training_jobs()
        result2 = runner.migrate_training_jobs()
        assert result2.skipped == 1
        assert result2.migrated == 0


# ─────────────────────────────────────────────────────────────────────────────
# 4. Model Versions Migration
# ─────────────────────────────────────────────────────────────────────────────


class TestModelVersionsMigration:
    def test_inserts_all_versions(self, runner):
        result = runner.migrate_model_versions()
        assert result.migrated == 2
        assert result.errors == 0

    def test_versions_visible_in_db(self, runner):
        from sqlalchemy import text
        runner.migrate_model_versions()
        with runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM model_versions")).scalar()
        assert count == 2

    def test_version_fields_correct(self, runner):
        from sqlalchemy import select

        from src.db.models.model_version import ModelVersionORM
        runner.migrate_model_versions()
        session = runner._SessionLocal()
        try:
            row = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == "clf_model",
                    ModelVersionORM.version == "v1",
                )
            ).scalar_one()
            assert row.status == "production"
            assert row.algorithm == "lightgbm"
            assert abs(float(row.primary_value) - 0.85) < 1e-4
        finally:
            session.close()

    def test_second_run_updates_status(self, runner, metadata_dir):
        """Re-migrating with a different status must update existing rows."""
        runner.migrate_model_versions()

        # Simulate status change in JSON (v1 demoted to staging)
        records = json.loads((metadata_dir / "model_registry.json").read_text())
        for r in records:
            if r["model_name"] == "clf_model" and r["version"] == "v1":
                r["status"] = "staging"
        (metadata_dir / "model_registry.json").write_text(
            json.dumps(records, indent=2), encoding="utf-8"
        )

        result2 = runner.migrate_model_versions()
        assert result2.updated == 2  # both versions updated (even if same status)
        assert result2.migrated == 0

        # Verify status was updated
        from sqlalchemy import select

        from src.db.models.model_version import ModelVersionORM
        session = runner._SessionLocal()
        try:
            row = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == "clf_model",
                    ModelVersionORM.version == "v1",
                )
            ).scalar_one()
            assert row.status == "staging"
        finally:
            session.close()

    def test_only_one_production_version_after_migration(self, runner):
        """After migration, only v1 must be 'production' for clf_model."""
        runner.migrate_model_versions()
        from sqlalchemy import select

        from src.db.models.model_version import ModelVersionORM
        session = runner._SessionLocal()
        try:
            prod_rows = session.execute(
                select(ModelVersionORM).where(
                    ModelVersionORM.model_name == "clf_model",
                    ModelVersionORM.status == "production",
                )
            ).scalars().all()
            assert len(prod_rows) == 1
            assert prod_rows[0].version == "v1"
        finally:
            session.close()


# ─────────────────────────────────────────────────────────────────────────────
# 5. Prediction Logs Migration
# ─────────────────────────────────────────────────────────────────────────────


class TestPredictionLogsMigration:
    def test_inserts_all_log_entries(self, runner):
        result = runner.migrate_prediction_logs()
        assert result.migrated == 2
        assert result.errors == 0

    def test_logs_visible_in_db(self, runner):
        from sqlalchemy import text
        runner.migrate_prediction_logs()
        with runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM prediction_logs")).scalar()
        assert count == 2

    def test_log_fields_correct(self, runner):
        from sqlalchemy import select

        from src.db.models.prediction_log import PredictionLogORM
        runner.migrate_prediction_logs()
        session = runner._SessionLocal()
        try:
            row = session.execute(
                select(PredictionLogORM).where(
                    PredictionLogORM.request_id == "req_20260605_100000_000001"
                )
            ).scalar_one()
            assert row.model_name == "clf_model"
            assert row.input_hash == "a1b2c3d4e5f6a7b8"
            assert len(row.input_hash) == 16  # hash only, no raw input
            assert abs(float(row.probability) - 0.85) < 1e-4
            assert row.caller == "api"
        finally:
            session.close()

    def test_no_raw_input_in_db(self, runner):
        """input_hash must be exactly 16 chars — no raw input stored."""
        from sqlalchemy import select

        from src.db.models.prediction_log import PredictionLogORM
        runner.migrate_prediction_logs()
        session = runner._SessionLocal()
        try:
            rows = session.execute(select(PredictionLogORM)).scalars().all()
            for row in rows:
                assert len(row.input_hash) == 16, (
                    f"request_id={row.request_id}: "
                    f"input_hash length {len(row.input_hash)} != 16"
                )
        finally:
            session.close()

    def test_skip_duplicate_logs(self, runner):
        runner.migrate_prediction_logs()
        result2 = runner.migrate_prediction_logs()
        assert result2.skipped == 2
        assert result2.migrated == 0

    def test_missing_jsonl_returns_empty(self, tmp_path):
        from scripts.migrate_json_to_postgres import MigrationRunner
        empty_dir = tmp_path / "empty2"
        empty_dir.mkdir()
        r = MigrationRunner(SQLITE_URL, empty_dir)
        result = r.migrate_prediction_logs()
        assert result.migrated == 0


# ─────────────────────────────────────────────────────────────────────────────
# 6. Idempotency
# ─────────────────────────────────────────────────────────────────────────────


class TestIdempotency:
    def test_full_migration_twice_same_db_counts(self, metadata_dir):
        """Running the full migration twice must not create duplicate rows."""
        from scripts.migrate_json_to_postgres import MigrationRunner
        from sqlalchemy import text

        def _counts(runner) -> dict:
            with runner._engine.connect() as conn:
                return {
                    "datasets": conn.execute(text("SELECT COUNT(*) FROM datasets")).scalar(),
                    "training_jobs": conn.execute(text("SELECT COUNT(*) FROM training_jobs")).scalar(),
                    "model_versions": conn.execute(text("SELECT COUNT(*) FROM model_versions")).scalar(),
                    "prediction_logs": conn.execute(text("SELECT COUNT(*) FROM prediction_logs")).scalar(),
                }

        runner = MigrationRunner(
            sync_url=SQLITE_URL,
            metadata_dir=metadata_dir,
        )
        runner.run()
        counts_1 = _counts(runner)

        runner.run()
        counts_2 = _counts(runner)

        assert counts_1 == counts_2

    def test_prediction_logs_idempotent(self, runner):
        runner.migrate_prediction_logs()
        runner.migrate_prediction_logs()
        from sqlalchemy import text
        with runner._engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM prediction_logs")).scalar()
        assert count == 2  # not 4


# ─────────────────────────────────────────────────────────────────────────────
# 7. Export: datasets
# ─────────────────────────────────────────────────────────────────────────────


class TestExportDatasets:
    def test_export_creates_datasets_json(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_datasets()

        out_dir = tmp_path / "exports"
        result = ExportRunner(sync_url=url, output_dir=out_dir).export_datasets()
        assert result.exported == 2
        assert (out_dir / "datasets.json").exists()

    def test_export_datasets_content_correct(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_datasets()

        out_dir = tmp_path / "exports"
        ExportRunner(sync_url=url, output_dir=out_dir).export_datasets()

        exported = json.loads((out_dir / "datasets.json").read_text())
        assert len(exported) == 2
        ids = {r["dataset_id"] for r in exported}
        assert "ds_20260605_0001" in ids
        assert "ds_20260605_0002" in ids


# ─────────────────────────────────────────────────────────────────────────────
# 8. Export: model_versions
# ─────────────────────────────────────────────────────────────────────────────


class TestExportModelVersions:
    def test_export_creates_model_registry_json(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_model_versions()

        out_dir = tmp_path / "exports"
        result = ExportRunner(url, out_dir).export_model_versions()

        assert result.exported == 2
        assert (out_dir / "model_registry.json").exists()

    def test_exported_model_status_preserved(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_model_versions()

        out_dir = tmp_path / "exports"
        ExportRunner(url, out_dir).export_model_versions()

        exported = json.loads((out_dir / "model_registry.json").read_text())
        by_version = {r["version"]: r for r in exported}
        assert by_version["v1"]["status"] == "production"
        assert by_version["v2"]["status"] == "staging"


# ─────────────────────────────────────────────────────────────────────────────
# 9. Export: prediction_logs
# ─────────────────────────────────────────────────────────────────────────────


class TestExportPredictionLogs:
    def test_export_creates_jsonl(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_prediction_logs()

        out_dir = tmp_path / "exports"
        result = ExportRunner(url, out_dir).export_prediction_logs()

        assert result.exported == 2
        assert (out_dir / "prediction_logs.jsonl").exists()

    def test_exported_logs_have_all_required_fields(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_prediction_logs()

        out_dir = tmp_path / "exports"
        ExportRunner(url, out_dir).export_prediction_logs()

        lines = (out_dir / "prediction_logs.jsonl").read_text().splitlines()
        assert len(lines) == 2
        for line in lines:
            entry = json.loads(line)
            for field in ("request_id", "model_name", "version", "input_hash",
                          "prediction", "caller", "latency_ms"):
                assert field in entry, f"Missing field: {field}"

    def test_exported_logs_no_raw_input(self, metadata_dir, tmp_path):
        """Exported input_hash must always be exactly 16 chars."""
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_prediction_logs()

        out_dir = tmp_path / "exports"
        ExportRunner(url, out_dir).export_prediction_logs()

        lines = (out_dir / "prediction_logs.jsonl").read_text().splitlines()
        for line in lines:
            entry = json.loads(line)
            assert len(entry["input_hash"]) == 16


# ─────────────────────────────────────────────────────────────────────────────
# 10. Round-trip (migrate → export → compare)
# ─────────────────────────────────────────────────────────────────────────────


class TestRoundTrip:
    def test_model_versions_round_trip(self, metadata_dir, tmp_path):
        """migrate model_versions then export → same count and fields."""
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        original = json.loads((metadata_dir / "model_registry.json").read_text())

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_model_versions()

        out_dir = tmp_path / "exports"
        ExportRunner(url, out_dir).export_model_versions()

        exported = json.loads((out_dir / "model_registry.json").read_text())

        assert len(exported) == len(original)
        by_key = {(r["model_name"], r["version"]): r for r in exported}
        for orig in original:
            key = (orig["model_name"], orig["version"])
            assert key in by_key
            exp = by_key[key]
            assert exp["status"] == orig["status"]
            assert exp["algorithm"] == orig["algorithm"]
            assert abs(exp["primary_value"] - orig["primary_value"]) < 1e-4

    def test_prediction_logs_round_trip(self, metadata_dir, tmp_path):
        """migrate prediction_logs then export → same request_ids."""
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        original_ids = set()
        for line in (metadata_dir / "prediction_logs.jsonl").read_text().splitlines():
            entry = json.loads(line)
            if entry.get("request_id"):
                original_ids.add(entry["request_id"])

        url = _file_sqlite_url(tmp_path)
        MigrationRunner(url, metadata_dir).migrate_prediction_logs()

        out_dir = tmp_path / "exports"
        ExportRunner(url, out_dir).export_prediction_logs()

        exported_ids = set()
        for line in (out_dir / "prediction_logs.jsonl").read_text().splitlines():
            entry = json.loads(line)
            if entry.get("request_id"):
                exported_ids.add(entry["request_id"])

        assert exported_ids == original_ids


# ─────────────────────────────────────────────────────────────────────────────
# 11. Export dry-run
# ─────────────────────────────────────────────────────────────────────────────


class TestExportDryRun:
    def test_export_dry_run_counts_without_writing(self, metadata_dir, tmp_path):
        from scripts.export_postgres_to_json import ExportRunner
        from scripts.migrate_json_to_postgres import MigrationRunner

        url = _file_sqlite_url(tmp_path)
        m = MigrationRunner(url, metadata_dir)
        m.migrate_datasets()
        m.migrate_model_versions()

        out_dir = tmp_path / "dry_exports"
        e = ExportRunner(url, out_dir, dry_run=True)
        results = e.run()

        # Dry run: no files written
        assert not out_dir.exists() or not any(out_dir.iterdir())
        # But counts are available
        ds_result = next(r for r in results if r.table == "datasets")
        assert ds_result.exported == 2
