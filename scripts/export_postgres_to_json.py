#!/usr/bin/env python3
"""Export PostgreSQL metadata tables back to JSON/JSONL files (rollback/backup tool).

Reads all rows from ``datasets``, ``training_jobs``, ``model_versions``, and
``prediction_logs`` tables and writes them to the same JSON/JSONL format that
the JSON backend uses.  This script serves two purposes:

1. **Rollback**: After switching to ``STORAGE_BACKEND=postgres``, you can use
   this script to regenerate the JSON files and then switch back to
   ``STORAGE_BACKEND=json`` with zero data loss.
2. **Backup**: Export a point-in-time snapshot of the DB to portable JSON files.

Output files (under ``--output-dir``, default ``outputs/exports/``):
  - ``datasets.json``           — JSON array
  - ``training_jobs.json``      — JSON array
  - ``model_registry.json``     — JSON array  (matches the json backend filename)
  - ``prediction_logs.jsonl``   — JSONL (one record per line)

Usage::

    # Export to default location (outputs/exports/)
    SYNC_DATABASE_URL=postgresql+psycopg2://fdam:pw@localhost:5432/fdam_ml \\
    python scripts/export_postgres_to_json.py

    # Export to a custom directory
    python scripts/export_postgres_to_json.py --output-dir outputs/exports/latest

    # Export only specific tables
    python scripts/export_postgres_to_json.py --only datasets
    python scripts/export_postgres_to_json.py --only model_versions

    # Dry run (counts only, no files written)
    python scripts/export_postgres_to_json.py --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

# ── Project root on sys.path ─────────────────────────────────────────────────
_PROJECT_ROOT = Path(__file__).parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from src.db.models.dataset import DatasetORM  # noqa: E402
from src.db.models.model_version import ModelVersionORM  # noqa: E402
from src.db.models.prediction_log import PredictionLogORM  # noqa: E402
from src.db.models.training_job import TrainingJobORM  # noqa: E402

_KST = timezone(timedelta(hours=9))
_ALL_TARGETS = ("datasets", "training_jobs", "model_versions", "prediction_logs")


# ─── Helpers ─────────────────────────────────────────────────────────────────
def _dt_to_iso(value: datetime | None) -> str | None:
    """Convert a datetime to KST ISO 8601 string, or return None."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=_KST)
    return value.astimezone(_KST).isoformat(timespec="seconds")


def _write_json(path: Path, data: list[dict[str, Any]]) -> None:
    """Write a list of dicts as a pretty-printed JSON array."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    """Write a list of dicts as a JSONL file (one JSON object per line)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")


# ─── ExportRunner ─────────────────────────────────────────────────────────────
@dataclass
class ExportResult:
    """Export result for a single table."""

    table: str
    exported: int = 0
    output_path: str = ""


class ExportRunner:
    """Exports PostgreSQL rows back to JSON/JSONL files.

    Args:
        sync_url:    SQLAlchemy synchronous DB URL.
        output_dir:  Directory to write exported files.
        dry_run:     When ``True``, count rows without writing files.
        targets:     Tuple of table names to export.
    """

    def __init__(
        self,
        sync_url: str,
        output_dir: Path,
        dry_run: bool = False,
        targets: tuple[str, ...] = _ALL_TARGETS,
    ) -> None:
        self.output_dir = output_dir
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
            from src.db.base import Base
            Base.metadata.create_all(self._engine)

    def _session(self) -> Session:
        return self._SessionLocal()

    # ── Datasets ─────────────────────────────────────────────────────────────

    def export_datasets(self) -> ExportResult:
        """Export ``datasets`` table → ``datasets.json``."""
        result = ExportResult(table="datasets")
        session = self._session()
        try:
            rows = session.execute(
                select(DatasetORM).order_by(DatasetORM.dataset_id.asc())
            ).scalars().all()

            records = [
                {
                    "dataset_id": r.dataset_id,
                    "dataset_name": r.dataset_name,
                    "source_type": r.source_type,
                    "source_path": r.source_path,
                    "original_filename": r.original_filename,
                    "file_hash": r.file_hash,
                    "row_count": r.row_count,
                    "column_count": r.column_count,
                    "schema_json": r.schema_json or {},
                    "missing_summary": r.missing_summary or {},
                    "created_at": _dt_to_iso(r.created_at),
                    "created_by": r.created_by,
                }
                for r in rows
            ]
            result.exported = len(records)

            if not self.dry_run:
                out = self.output_dir / "datasets.json"
                _write_json(out, records)
                result.output_path = str(out)

        finally:
            session.close()
        return result

    # ── Training Jobs ─────────────────────────────────────────────────────────

    def export_training_jobs(self) -> ExportResult:
        """Export ``training_jobs`` table → ``training_jobs.json``."""
        result = ExportResult(table="training_jobs")
        session = self._session()
        try:
            rows = session.execute(
                select(TrainingJobORM).order_by(TrainingJobORM.job_id.asc())
            ).scalars().all()

            records = [
                {
                    "job_id": r.job_id,
                    "dataset_id": r.dataset_id,
                    "model_name": r.model_name,
                    "task": r.task,
                    "target": r.target,
                    "selected_models": list(r.selected_models or []),
                    "primary_metric": r.primary_metric,
                    "threshold": float(r.threshold) if r.threshold is not None else 0.5,
                    "promote": bool(r.promote),
                    "status": r.status,
                    "created_at": _dt_to_iso(r.created_at),
                    "started_at": _dt_to_iso(r.started_at),
                    "finished_at": _dt_to_iso(r.finished_at),
                    "error_message": r.error_message,
                    "result_model_name": r.result_model_name,
                    "result_version": r.result_version,
                    "metrics_summary": dict(r.metrics_summary) if r.metrics_summary else None,
                }
                for r in rows
            ]
            result.exported = len(records)

            if not self.dry_run:
                out = self.output_dir / "training_jobs.json"
                _write_json(out, records)
                result.output_path = str(out)

        finally:
            session.close()
        return result

    # ── Model Versions ────────────────────────────────────────────────────────

    def export_model_versions(self) -> ExportResult:
        """Export ``model_versions`` table → ``model_registry.json``.

        Uses ``model_registry.json`` as the filename to match the JSON backend.
        """
        result = ExportResult(table="model_versions")
        session = self._session()
        try:
            rows = session.execute(
                select(ModelVersionORM).order_by(
                    ModelVersionORM.model_name.asc(),
                    ModelVersionORM.version.asc(),
                )
            ).scalars().all()

            records = [
                {
                    "model_name": r.model_name,
                    "version": r.version,
                    "task": r.task,
                    "algorithm": r.algorithm,
                    "status": r.status,
                    "model_dir": r.model_dir,
                    "primary_metric": r.primary_metric,
                    "primary_value": float(r.primary_value) if r.primary_value is not None else 0.0,
                    "created_at": _dt_to_iso(r.created_at),
                    "metrics": dict(r.metrics) if r.metrics else {},
                    "feature_schema": dict(r.feature_schema) if r.feature_schema else {},
                }
                for r in rows
            ]
            result.exported = len(records)

            if not self.dry_run:
                out = self.output_dir / "model_registry.json"
                _write_json(out, records)
                result.output_path = str(out)

        finally:
            session.close()
        return result

    # ── Prediction Logs ───────────────────────────────────────────────────────

    def export_prediction_logs(self) -> ExportResult:
        """Export ``prediction_logs`` table → ``prediction_logs.jsonl``."""
        result = ExportResult(table="prediction_logs")
        session = self._session()
        try:
            rows = session.execute(
                select(PredictionLogORM).order_by(PredictionLogORM.id.asc())
            ).scalars().all()

            def _pred_value(raw: float | None) -> int | float | None:
                if raw is None:
                    return None
                f = float(raw)
                return int(f) if f == int(f) else f

            records = [
                {
                    "request_id": r.request_id,
                    "model_name": r.model_name,
                    "version": r.version,
                    "input_hash": r.input_hash,
                    "prediction": _pred_value(r.prediction),
                    "probability": float(r.probability) if r.probability is not None else None,
                    "score": float(r.score) if r.score is not None else None,
                    "predicted_at": _dt_to_iso(r.predicted_at),
                    "caller": r.caller,
                    "latency_ms": float(r.latency_ms) if r.latency_ms is not None else 0.0,
                }
                for r in rows
            ]
            result.exported = len(records)

            if not self.dry_run:
                out = self.output_dir / "prediction_logs.jsonl"
                _write_jsonl(out, records)
                result.output_path = str(out)

        finally:
            session.close()
        return result

    # ── Orchestrator ──────────────────────────────────────────────────────────

    def run(self) -> list[ExportResult]:
        """Execute export for all selected targets and return results."""
        mode = "DRY RUN — " if self.dry_run else ""
        print(f"\n{mode}Starting export: {', '.join(self.targets)}")
        print(f"  Output dir: {self.output_dir}")

        ordered = [t for t in _ALL_TARGETS if t in self.targets]
        results = []

        for target in ordered:
            print(f"\n[{target}]")
            if target == "datasets":
                r = self.export_datasets()
            elif target == "training_jobs":
                r = self.export_training_jobs()
            elif target == "model_versions":
                r = self.export_model_versions()
            elif target == "prediction_logs":
                r = self.export_prediction_logs()
            else:
                continue

            results.append(r)
            if self.dry_run:
                print(f"  {r.table}: {r.exported} rows (dry run, no file written)")
            else:
                print(f"  {r.table}: {r.exported} rows → {r.output_path}")

        return results


# ─── CLI ─────────────────────────────────────────────────────────────────────
def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export PostgreSQL tables back to JSON/JSONL files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to write exported files. Defaults to outputs/exports/.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Count rows without writing files.",
    )
    parser.add_argument(
        "--only",
        choices=[*_ALL_TARGETS, "all"],
        default="all",
        metavar="TABLE",
        help=f"Export only this table. Choices: {', '.join(_ALL_TARGETS)}, all.",
    )
    parser.add_argument(
        "--sync-url",
        default=None,
        help="SQLAlchemy synchronous DB URL. Defaults to SYNC_DATABASE_URL env var.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    from src.config.settings import get_settings
    settings = get_settings()

    sync_url = args.sync_url or settings.SYNC_DATABASE_URL
    output_dir = args.output_dir or (Path(".") / "outputs" / "exports")
    targets = _ALL_TARGETS if args.only == "all" else (args.only,)

    print(f"DB URL    : {sync_url}")

    try:
        runner = ExportRunner(
            sync_url=sync_url,
            output_dir=output_dir,
            dry_run=args.dry_run,
            targets=targets,
        )
        results = runner.run()

        total = sum(r.exported for r in results)
        print(f"\nTotal rows exported: {total}")

    except Exception as exc:
        print(f"\n[FATAL] {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
