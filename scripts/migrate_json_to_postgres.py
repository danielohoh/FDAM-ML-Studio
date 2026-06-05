#!/usr/bin/env python3
"""Migrate JSON/JSONL metadata files to PostgreSQL.

Reads existing ``metadata/`` files and upserts each record into the PostgreSQL
``datasets``, ``training_jobs``, ``model_versions``, and ``prediction_logs``
tables.  The script is **idempotent**: running it multiple times is safe
because each table uses its business key for conflict detection.

Idempotency policy per table:
  - ``datasets``        — skip if ``dataset_id`` already exists
  - ``training_jobs``   — skip if ``job_id`` already exists
  - ``model_versions``  — upsert (insert if new; UPDATE status if already exists)
  - ``prediction_logs`` — skip if ``request_id`` already exists

Migration order:
  datasets → training_jobs → model_versions → prediction_logs

Usage::

    # Dry run (shows counts, writes nothing)
    python scripts/migrate_json_to_postgres.py --dry-run

    # Full migration (reads SYNC_DATABASE_URL from environment)
    SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \\
    python scripts/migrate_json_to_postgres.py

    # Specific tables only
    python scripts/migrate_json_to_postgres.py --only datasets
    python scripts/migrate_json_to_postgres.py --only training_jobs
    python scripts/migrate_json_to_postgres.py --only model_versions
    python scripts/migrate_json_to_postgres.py --only prediction_logs

    # Custom metadata directory
    python scripts/migrate_json_to_postgres.py --metadata-dir /path/to/metadata

Exit codes:
  0  — success (including dry-run)
  1  — fatal error (file missing, DB connection failed, etc.)
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ── Project root on sys.path ─────────────────────────────────────────────────
# Support running the script both from the project root and from scripts/.
_PROJECT_ROOT = Path(__file__).parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from src.db.base import Base  # noqa: E402
from src.db.models.dataset import DatasetORM  # noqa: E402
from src.db.models.model_version import ModelVersionORM  # noqa: E402
from src.db.models.prediction_log import PredictionLogORM  # noqa: E402
from src.db.models.training_job import TrainingJobORM  # noqa: E402

# ── Constants ────────────────────────────────────────────────────────────────
_KST = timezone(timedelta(hours=9))
_ALL_TARGETS = ("datasets", "training_jobs", "model_versions", "prediction_logs")
_JSONL_BATCH = 500  # batch size for prediction_logs insert


# ─── Result ──────────────────────────────────────────────────────────────────
@dataclass
class TableResult:
    """Migration result for a single table."""

    table: str
    migrated: int = 0
    skipped: int = 0
    updated: int = 0
    errors: int = 0
    error_messages: list[str] = field(default_factory=list)

    def total(self) -> int:
        return self.migrated + self.skipped + self.updated + self.errors

    def __str__(self) -> str:
        parts = [f"  {self.table}:"]
        if not self.error_messages or self.total() > 0:
            parts.append(
                f"    migrated={self.migrated}  skipped={self.skipped}"
                f"  updated={self.updated}  errors={self.errors}"
            )
        for msg in self.error_messages[:5]:
            parts.append(f"    ERROR: {msg}")
        if len(self.error_messages) > 5:
            parts.append(f"    ... and {len(self.error_messages) - 5} more errors")
        return "\n".join(parts)


@dataclass
class MigrationReport:
    """Aggregated migration report."""

    dry_run: bool
    results: list[TableResult] = field(default_factory=list)

    def print(self) -> None:
        mode = "[DRY RUN]" if self.dry_run else "[LIVE]"
        print(f"\n{'=' * 60}")
        print(f"Migration Report {mode}")
        print(f"{'=' * 60}")
        for r in self.results:
            print(str(r))
        total_m = sum(r.migrated for r in self.results)
        total_s = sum(r.skipped for r in self.results)
        total_u = sum(r.updated for r in self.results)
        total_e = sum(r.errors for r in self.results)
        print(f"{'─' * 60}")
        print(f"  TOTAL  migrated={total_m}  skipped={total_s}"
              f"  updated={total_u}  errors={total_e}")
        print(f"{'=' * 60}\n")


# ─── Helpers ─────────────────────────────────────────────────────────────────
def _parse_dt(value: str | None) -> datetime | None:
    """Parse an ISO 8601 string to a timezone-aware datetime, or return None."""
    if value is None:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_KST)
        return dt
    except ValueError:
        return None


def _load_json_array(path: Path) -> list[dict[str, Any]]:
    """Read a JSON file containing an array of objects."""
    if not path.exists():
        print(f"  [WARN] File not found: {path}  (skipping)")
        return []
    try:
        text = path.read_text("utf-8").strip()
        if not text:
            return []
        data = json.loads(text)
        if not isinstance(data, list):
            print(f"  [WARN] {path} is not a JSON array  (skipping)")
            return []
        return data
    except json.JSONDecodeError as exc:
        print(f"  [ERROR] Cannot parse {path}: {exc}")
        return []


def _iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Yield dicts from a JSONL file, skipping malformed lines."""
    if not path.exists():
        print(f"  [WARN] File not found: {path}  (skipping)")
        return
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"  [WARN] Malformed JSON at line {lineno}: {exc}")


# ─── MigrationRunner ─────────────────────────────────────────────────────────
class MigrationRunner:
    """Orchestrates JSON → PostgreSQL migration.

    Args:
        sync_url:     SQLAlchemy synchronous DB URL.
        metadata_dir: Path to the directory containing JSON/JSONL files.
        dry_run:      When ``True``, read and count but do not write to DB.
        targets:      Iterable of table names to migrate.  Defaults to all.
    """

    def __init__(
        self,
        sync_url: str,
        metadata_dir: Path,
        dry_run: bool = False,
        targets: tuple[str, ...] = _ALL_TARGETS,
    ) -> None:
        self.metadata_dir = metadata_dir
        self.dry_run = dry_run
        self.targets = targets

        connect_args = {"check_same_thread": False} if "sqlite" in sync_url else {}
        self._engine = create_engine(
            sync_url, connect_args=connect_args, pool_pre_ping=True
        )
        self._SessionLocal = sessionmaker(
            bind=self._engine, autoflush=False, autocommit=False
        )

        # Auto-create tables for SQLite (dev/test). PostgreSQL uses Alembic.
        if "sqlite" in sync_url:
            Base.metadata.create_all(self._engine)

    @contextmanager
    def _session(self) -> Iterator[Session]:
        session = self._SessionLocal()
        try:
            yield session
            if not self.dry_run:
                session.commit()
            else:
                session.rollback()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ── Datasets ─────────────────────────────────────────────────────────────

    def migrate_datasets(self) -> TableResult:
        """Migrate ``metadata/datasets.json`` → ``datasets`` table."""
        result = TableResult(table="datasets")
        path = self.metadata_dir / "datasets.json"
        records = _load_json_array(path)
        print(f"  datasets: {len(records)} records in JSON file")

        with self._session() as session:
            for raw in records:
                dataset_id = raw.get("dataset_id")
                if not dataset_id:
                    result.errors += 1
                    result.error_messages.append(f"Missing dataset_id: {raw}")
                    continue
                try:
                    existing = session.execute(
                        select(DatasetORM).where(DatasetORM.dataset_id == dataset_id)
                    ).scalar_one_or_none()

                    if existing is not None:
                        result.skipped += 1
                        continue

                    if not self.dry_run:
                        row = DatasetORM(
                            dataset_id=raw["dataset_id"],
                            dataset_name=raw.get("dataset_name", ""),
                            source_type=raw.get("source_type", "csv"),
                            source_path=raw.get("source_path", ""),
                            original_filename=raw.get("original_filename", ""),
                            file_hash=raw.get("file_hash", ""),
                            row_count=int(raw.get("row_count", 0)),
                            column_count=int(raw.get("column_count", 0)),
                            schema_json=raw.get("schema_json") or {},
                            missing_summary=raw.get("missing_summary") or {},
                            created_by=raw.get("created_by", "local_user"),
                            created_at=_parse_dt(raw.get("created_at")),
                        )
                        session.add(row)
                    result.migrated += 1

                except Exception as exc:
                    result.errors += 1
                    result.error_messages.append(f"dataset_id={dataset_id}: {exc}")

        return result

    # ── Training Jobs ─────────────────────────────────────────────────────────

    def migrate_training_jobs(self) -> TableResult:
        """Migrate ``metadata/training_jobs.json`` → ``training_jobs`` table.

        Jobs whose ``dataset_id`` does not exist in the ``datasets`` table are
        skipped with a warning (FK constraint would fail on PostgreSQL).
        """
        result = TableResult(table="training_jobs")
        path = self.metadata_dir / "training_jobs.json"
        records = _load_json_array(path)
        print(f"  training_jobs: {len(records)} records in JSON file")

        with self._session() as session:
            for raw in records:
                job_id = raw.get("job_id")
                if not job_id:
                    result.errors += 1
                    result.error_messages.append(f"Missing job_id: {raw}")
                    continue
                try:
                    dataset_id = raw.get("dataset_id", "")

                    # In dry-run mode, skip the FK check so counts reflect
                    # what *would* be migrated assuming datasets are migrated first.
                    if not self.dry_run:
                        dataset_exists = session.execute(
                            select(DatasetORM.dataset_id).where(
                                DatasetORM.dataset_id == dataset_id
                            )
                        ).scalar_one_or_none()
                        if dataset_exists is None:
                            result.skipped += 1
                            result.error_messages.append(
                                f"job_id={job_id}: dataset_id={dataset_id!r} "
                                "not found in datasets table — skipping (run datasets migration first)"
                            )
                            continue

                    existing = session.execute(
                        select(TrainingJobORM).where(TrainingJobORM.job_id == job_id)
                    ).scalar_one_or_none()

                    if existing is not None:
                        result.skipped += 1
                        continue

                    if not self.dry_run:
                        row = TrainingJobORM(
                            job_id=raw["job_id"],
                            dataset_id=dataset_id,
                            model_name=raw.get("model_name", ""),
                            task=raw.get("task", "classification"),
                            target=raw.get("target"),
                            selected_models=raw.get("selected_models") or [],
                            primary_metric=raw.get("primary_metric"),
                            threshold=float(raw.get("threshold", 0.5)),
                            promote=bool(raw.get("promote", False)),
                            status=raw.get("status", "pending"),
                            started_at=_parse_dt(raw.get("started_at")),
                            finished_at=_parse_dt(raw.get("finished_at")),
                            error_message=raw.get("error_message"),
                            result_model_name=raw.get("result_model_name"),
                            result_version=raw.get("result_version"),
                            metrics_summary=raw.get("metrics_summary"),
                            created_at=_parse_dt(raw.get("created_at")),
                        )
                        session.add(row)
                    result.migrated += 1

                except Exception as exc:
                    result.errors += 1
                    result.error_messages.append(f"job_id={job_id}: {exc}")

        return result

    # ── Model Versions ────────────────────────────────────────────────────────

    def migrate_model_versions(self) -> TableResult:
        """Migrate ``metadata/model_registry.json`` → ``model_versions`` table.

        Existing rows are updated to reflect the current ``status`` (e.g. if a
        model was promoted or archived after a previous migration run).
        """
        result = TableResult(table="model_versions")
        path = self.metadata_dir / "model_registry.json"
        records = _load_json_array(path)
        print(f"  model_versions: {len(records)} records in JSON file")

        with self._session() as session:
            for raw in records:
                model_name = raw.get("model_name")
                version = raw.get("version")
                if not model_name or not version:
                    result.errors += 1
                    result.error_messages.append(
                        f"Missing model_name or version: {raw}"
                    )
                    continue
                try:
                    existing = session.execute(
                        select(ModelVersionORM).where(
                            ModelVersionORM.model_name == model_name,
                            ModelVersionORM.version == version,
                        )
                    ).scalar_one_or_none()

                    if existing is not None:
                        # Update status to reflect current lifecycle state
                        if not self.dry_run:
                            existing.status = raw.get("status", existing.status)
                        result.updated += 1
                        continue

                    if not self.dry_run:
                        row = ModelVersionORM(
                            model_name=model_name,
                            version=version,
                            task=raw.get("task", "classification"),
                            algorithm=raw.get("algorithm", ""),
                            status=raw.get("status", "experiment"),
                            model_dir=raw.get("model_dir", ""),
                            primary_metric=raw.get("primary_metric", ""),
                            primary_value=float(raw.get("primary_value", 0.0)),
                            metrics=raw.get("metrics") or {},
                            feature_schema=raw.get("feature_schema") or {},
                            created_at=_parse_dt(raw.get("created_at")),
                        )
                        session.add(row)
                    result.migrated += 1

                except Exception as exc:
                    result.errors += 1
                    result.error_messages.append(
                        f"model_name={model_name} version={version}: {exc}"
                    )

        return result

    # ── Prediction Logs ───────────────────────────────────────────────────────

    def migrate_prediction_logs(self) -> TableResult:
        """Migrate ``metadata/prediction_logs.jsonl`` → ``prediction_logs`` table.

        Streams the JSONL file line-by-line for memory efficiency.  Lines
        without a ``request_id`` are skipped.
        """
        result = TableResult(table="prediction_logs")
        path = self.metadata_dir / "prediction_logs.jsonl"

        if not path.exists():
            print(f"  prediction_logs: file not found: {path}")
            return result

        # Count lines for reporting (without loading all into memory)
        total_lines = sum(1 for ln in path.open("r", encoding="utf-8") if ln.strip())
        print(f"  prediction_logs: {total_lines} non-empty lines in JSONL file")

        with self._session() as session:
            batch: list[dict[str, Any]] = []

            def _flush_batch(batch: list[dict[str, Any]]) -> None:
                """Check-then-insert for a batch of records."""
                for raw in batch:
                    request_id = raw.get("request_id")
                    if not request_id:
                        result.skipped += 1
                        continue
                    existing = session.execute(
                        select(PredictionLogORM.request_id).where(
                            PredictionLogORM.request_id == request_id
                        )
                    ).scalar_one_or_none()
                    if existing is not None:
                        result.skipped += 1
                        continue
                    if not self.dry_run:
                        try:
                            row = PredictionLogORM(
                                request_id=request_id,
                                model_name=raw.get("model_name", ""),
                                version=raw.get("version", ""),
                                input_hash=raw.get("input_hash", ""),
                                prediction=float(
                                    raw["prediction"]
                                    if raw.get("prediction") is not None
                                    else 0.0
                                ),
                                probability=(
                                    float(raw["probability"])
                                    if raw.get("probability") is not None
                                    else None
                                ),
                                score=(
                                    float(raw["score"])
                                    if raw.get("score") is not None
                                    else None
                                ),
                                caller=raw.get("caller", "api"),
                                latency_ms=float(raw.get("latency_ms", 0.0)),
                                # predicted_at: server_default; we don't override
                                # to keep migration lightweight and consistent.
                            )
                            session.add(row)
                            result.migrated += 1
                        except Exception as exc:
                            result.errors += 1
                            result.error_messages.append(
                                f"request_id={request_id}: {exc}"
                            )
                    else:
                        result.migrated += 1  # dry-run count

            for raw in _iter_jsonl(path):
                request_id = raw.get("request_id")
                if not request_id:
                    result.skipped += 1
                    continue
                batch.append(raw)
                if len(batch) >= _JSONL_BATCH:
                    _flush_batch(batch)
                    batch.clear()

            if batch:
                _flush_batch(batch)

        return result

    # ── Orchestrator ──────────────────────────────────────────────────────────

    def run(self) -> MigrationReport:
        """Execute migration for all selected targets and return the report."""
        report = MigrationReport(dry_run=self.dry_run)
        mode = "DRY RUN — " if self.dry_run else ""

        print(f"\n{mode}Starting migration: {', '.join(self.targets)}")
        print(f"  Metadata dir : {self.metadata_dir}")
        print(f"  Targets      : {', '.join(self.targets)}")

        # Preserve FK-safe order: datasets must precede training_jobs
        ordered = [t for t in _ALL_TARGETS if t in self.targets]

        for target in ordered:
            print(f"\n[{target}]")
            if target == "datasets":
                report.results.append(self.migrate_datasets())
            elif target == "training_jobs":
                report.results.append(self.migrate_training_jobs())
            elif target == "model_versions":
                report.results.append(self.migrate_model_versions())
            elif target == "prediction_logs":
                report.results.append(self.migrate_prediction_logs())

        return report


# ─── Verification ─────────────────────────────────────────────────────────────

def verify_migration(runner: MigrationRunner, metadata_dir: Path) -> None:
    """Compare JSON file counts against DB counts and print a summary."""
    print("\n[Verification]")
    engine = runner._engine

    from sqlalchemy import text

    with engine.connect() as conn:
        for table, json_file, json_type in [
            ("datasets", "datasets.json", "json"),
            ("training_jobs", "training_jobs.json", "json"),
            ("model_versions", "model_registry.json", "json"),
            ("prediction_logs", "prediction_logs.jsonl", "jsonl"),
        ]:
            # Count in DB
            db_count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()

            # Count in file
            fpath = metadata_dir / json_file
            if not fpath.exists():
                file_count = 0
            elif json_type == "json":
                raw = _load_json_array(fpath)
                file_count = len(raw)
            else:
                file_count = sum(
                    1 for ln in fpath.open("r", encoding="utf-8")
                    if ln.strip() and json.loads(ln).get("request_id")
                )

            match = "✓" if db_count >= file_count else "✗"
            print(
                f"  {match} {table:<20} file={file_count:>6}  db={db_count:>6}"
            )

    # Check model_versions production uniqueness
    with engine.connect() as conn:
        prod_check = conn.execute(text(
            "SELECT model_name, COUNT(*) as cnt FROM model_versions "
            "WHERE status='production' GROUP BY model_name HAVING COUNT(*) > 1"
        )).fetchall()
        if prod_check:
            print("  ✗ WARN: Multiple production versions per model_name:")
            for row in prod_check:
                print(f"    model_name={row[0]}  count={row[1]}")
        else:
            print("  ✓ model_versions: at most one production per model_name")

    # Check prediction_logs has no raw input (input_hash is always 16 chars)
    with engine.connect() as conn:
        bad_hash = conn.execute(text(
            "SELECT COUNT(*) FROM prediction_logs WHERE LENGTH(input_hash) != 16"
        )).scalar()
        if bad_hash:
            print(f"  ✗ WARN: {bad_hash} prediction_logs rows have invalid input_hash")
        else:
            print("  ✓ prediction_logs: all input_hash values are 16-char hashes")


# ─── CLI ─────────────────────────────────────────────────────────────────────
def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Migrate JSON/JSONL metadata files to PostgreSQL.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count records without writing to the database.",
    )
    parser.add_argument(
        "--only",
        choices=[*_ALL_TARGETS, "all"],
        default="all",
        metavar="TABLE",
        help=(
            "Migrate only this table. "
            f"Choices: {', '.join(_ALL_TARGETS)}, all (default)."
        ),
    )
    parser.add_argument(
        "--metadata-dir",
        type=Path,
        default=None,
        help=(
            "Path to the metadata directory. "
            "Defaults to METADATA_DIR env var or ./metadata."
        ),
    )
    parser.add_argument(
        "--sync-url",
        default=None,
        help=(
            "SQLAlchemy synchronous DB URL. "
            "Defaults to SYNC_DATABASE_URL env var."
        ),
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Run count verification after migration.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    # ── Resolve settings ─────────────────────────────────────────────────────
    from src.config.settings import get_settings
    settings = get_settings()

    sync_url = args.sync_url or settings.SYNC_DATABASE_URL
    metadata_dir = args.metadata_dir or settings.METADATA_DIR
    targets = _ALL_TARGETS if args.only == "all" else (args.only,)

    print(f"DB URL      : {sync_url}")
    print(f"Metadata dir: {metadata_dir}")

    try:
        runner = MigrationRunner(
            sync_url=sync_url,
            metadata_dir=Path(metadata_dir),
            dry_run=args.dry_run,
            targets=targets,
        )
        report = runner.run()
        report.print()

        if args.verify and not args.dry_run:
            verify_migration(runner, Path(metadata_dir))

    except Exception as exc:
        print(f"\n[FATAL] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
