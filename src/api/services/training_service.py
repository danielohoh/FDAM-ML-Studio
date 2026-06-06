"""Training Job Service — orchestrates the full ML training pipeline.

This module is a thin service wrapper around the existing Phase 1 pipeline
modules. It:

1. Looks up a registered dataset by ``dataset_id``.
2. Resolves the model candidate list via :func:`~src.models.selector.select_models`.
3. Creates a :class:`~src.jobs.job_registry.TrainingJobRecord` (status=pending).
4. Runs the full pipeline synchronously (identical logic to
   :mod:`src.cli.train_cmd` but without any Typer / stdout coupling).
5. Updates the job record on success or failure.

The router layer (``src/api/routers/training.py``) calls only the three
public functions exposed here; no pipeline logic lives in the router.

Pipeline sequence (mirrors train_cmd.py steps 3-17)::

    load_csv → profile_dataset → clean_dataframe → check_leakage →
    encode_categoricals → split_dataset → train_all → evaluate_model (xN) →
    select_best_model → FeatureSchema → save_model → promote_to_production?
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from src.api.schemas.training import TrainingJobRequest
from src.config.constants import JOB_FAILED, JOB_RUNNING, JOB_SUCCESS
from src.datasets.loader import load_csv
from src.datasets.profiler import profile_dataset
from src.datasets.registry import DatasetRecord
from src.evaluation.evaluator import ModelMetrics, evaluate_model, select_best_model
from src.jobs.job_registry import TrainingJobRecord
from src.models.selector import select_models
from src.models.trainer import train_all
from src.preprocessing.cleaner import clean_dataframe
from src.preprocessing.encoder import encode_categoricals
from src.preprocessing.feature_schema import FeatureSchema
from src.preprocessing.leakage_checker import check_leakage
from src.preprocessing.splitter import split_dataset
from src.registry.model_registry import ModelRecord
from src.registry.model_saver import save_model
from src.repositories import (
    get_dataset_repository,
    get_model_version_repository,
    get_training_job_repository,
)

logger = logging.getLogger(__name__)

_KST = timezone(timedelta(hours=9))


# ─── Custom exceptions ────────────────────────────────────────────────────────

class DatasetNotFoundError(LookupError):
    """Raised when a dataset_id is not found in the Dataset Registry."""

    def __init__(self, dataset_id: str) -> None:
        self.dataset_id = dataset_id
        super().__init__(f"Dataset '{dataset_id}' not found in the registry.")


class ModelSelectionValidationError(ValueError):
    """Raised when the requested model list is invalid for the given task."""


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _now_kst() -> str:
    return datetime.now(_KST).isoformat(timespec="seconds")


def _default_metric(task: str) -> str:
    return {
        "classification": "f1",
        "regression": "rmse",
        "anomaly": "anomaly_ratio",
    }.get(task, "f1")


# ─── Internal pipeline ────────────────────────────────────────────────────────

def _run_pipeline(
    ds: DatasetRecord,
    req: TrainingJobRequest,
    selected_models: list[str],
) -> tuple[ModelRecord, ModelMetrics]:
    """Execute the full training pipeline and return (ModelRecord, ModelMetrics).

    This is a direct port of the orchestration logic in ``train_cmd.py``
    (steps 3-16), adapted for non-CLI usage:
    - No typer.echo() — uses logger instead.
    - No raise typer.Exit() — raises plain exceptions.
    - Dataset registration is skipped (dataset already registered by ID).

    Args:
        ds: The registered dataset record (provides ``source_path``).
        req: The validated training job request.
        selected_models: Resolved list of model keys from ``select_models()``.

    Returns:
        Tuple of (saved ModelRecord, best ModelMetrics).

    Raises:
        RuntimeError: If all model training attempts fail.
        Any exception from the pipeline modules (propagated as-is).
    """
    # ── Step 3: Load CSV ──────────────────────────────────────────────────
    df = load_csv(ds.source_path)
    logger.info(
        "Loaded dataset %s: %d rows x %d columns",
        ds.dataset_id,
        df.shape[0],
        df.shape[1],
    )

    # ── Step 4: Profile ───────────────────────────────────────────────────
    profile = profile_dataset(df)

    # ── Step 5: Clean ─────────────────────────────────────────────────────
    clean_target = req.target if req.task != "anomaly" else None
    clean = clean_dataframe(df, profile, target=clean_target)

    # ── Step 6: Leakage check ─────────────────────────────────────────────
    leakage = None
    if clean_target is not None:
        leakage = check_leakage(list(clean.df.columns), clean_target)
        for warning in leakage.warnings:
            logger.warning("Leakage warning: %s", warning)

    # ── Step 7: Encode categoricals ───────────────────────────────────────
    enc = encode_categoricals(clean.df, clean.categorical_cols)

    # ── Step 8: Split ─────────────────────────────────────────────────────
    split = split_dataset(enc.df, clean.target_series, req.task)

    # ── Step 9: Train all ─────────────────────────────────────────────────
    logger.info("Training %d candidate model(s): %s", len(selected_models), selected_models)
    results = train_all(req.task, selected_models, split.X_train, split.y_train)
    successful = [r for r in results if r.success]

    for r in results:
        if r.success:
            logger.info("  [%s] ✓ %.2fs", r.model_key, r.fit_time_sec)
        else:
            logger.warning("  [%s] ✗ %s", r.model_key, r.error_message)

    if not successful:
        raise RuntimeError("All model training attempts failed.")

    # ── Step 10: Evaluate ─────────────────────────────────────────────────
    metrics_list: list[ModelMetrics] = []
    for r in successful:
        x_eval = (
            split.X_test
            if split.X_test is not None and len(split.X_test) > 0
            else split.X_train
        )
        y_eval = split.y_test if req.task != "anomaly" else None
        m = evaluate_model(r.model, x_eval, y_eval, req.task, r.model_key, req.primary_metric)
        metrics_list.append(m)

    # ── Step 11: Select best model ────────────────────────────────────────
    best_metrics = select_best_model(metrics_list, req.task, req.primary_metric)

    if best_metrics is None:
        # Anomaly: no auto-selection — take the first successful result
        logger.warning(
            "Anomaly models require human review. Using first successfully trained model."
        )
        best_metrics = metrics_list[0]

    # ── Step 12: Locate best trained result ───────────────────────────────
    best_trained = next(
        (r for r in successful if r.model_key == best_metrics.model_key),
        successful[0],
    )
    logger.info(
        "Best model: %s (%s=%.4f)",
        best_trained.model_key,
        req.primary_metric or _default_metric(req.task),
        best_metrics.primary_value,
    )

    # ── Step 13: Build feature schema ─────────────────────────────────────
    schema = FeatureSchema(
        numeric_features=clean.numeric_cols,
        categorical_features=clean.categorical_cols,
        excluded_features=clean.excluded_cols + clean.datetime_dropped,
        leakage_warnings=leakage.warnings if leakage is not None else [],
    )

    # ── Step 14: Save model ───────────────────────────────────────────────
    record = save_model(
        best_trained.model,
        req.model_name,
        req.task,
        best_trained.model_key,
        best_metrics,
        schema,
        req.primary_metric or _default_metric(req.task),
        threshold=req.threshold,
        feature_names=list(enc.df.columns),
        target_series=clean.target_series,
        workspace_id=getattr(req, "workspace_id", None),
        company_id=getattr(req, "company_id", None),
        brand_id=getattr(req, "brand_id", None),
        model_type_code=getattr(req, "model_type_code", None),
        template_id=getattr(req, "template_id", None),
        dataset_id=req.dataset_id,
    )
    logger.info("Model saved: %s %s → %s", record.model_name, record.version, record.model_dir)

    return record, best_metrics


# ─── Public API ──────────────────────────────────────────────────────────────

def run_training_job(req: TrainingJobRequest) -> TrainingJobRecord:
    """Create a training job, execute the full pipeline, and persist the result.

    Execution is synchronous (MVP). The job record is persisted at each
    status transition so that GET /training/jobs/{job_id} always returns
    the latest state.

    Args:
        req: Validated :class:`~src.api.schemas.training.TrainingJobRequest`.

    Returns:
        The finalized :class:`~src.jobs.job_registry.TrainingJobRecord`
        with ``status="success"`` or ``status="failed"``.

    Raises:
        DatasetNotFoundError: If ``req.dataset_id`` is not in the registry.
        ModelSelectionValidationError: If ``req.models`` contains unknown keys.
    """
    # ── 1. Dataset lookup ─────────────────────────────────────────────────
    ds = get_dataset_repository().get_by_id(req.dataset_id)
    if ds is None:
        raise DatasetNotFoundError(req.dataset_id)

    # ── 2. Resolve model list (early validation before job creation) ──────
    from src.models.selector import ModelSelectionError

    try:
        selected = select_models(req.task, req.models)
    except ModelSelectionError as exc:
        raise ModelSelectionValidationError(str(exc)) from exc

    # ── 3. Create job (status=pending) ────────────────────────────────────
    _job_repo = get_training_job_repository()
    job = _job_repo.create_job(
        dataset_id=req.dataset_id,
        model_name=req.model_name,
        task=req.task,
        target=req.target,
        selected_models=selected,
        primary_metric=req.primary_metric,
        threshold=req.threshold,
        promote=req.promote,
        workspace_id=getattr(req, "workspace_id", None),
        company_id=getattr(req, "company_id", None),
        brand_id=getattr(req, "brand_id", None),
        model_type_code=getattr(req, "model_type_code", None),
        template_id=getattr(req, "template_id", None),
    )
    logger.info("Training job created: %s", job.job_id)

    try:
        # ── 4. Mark running ───────────────────────────────────────────────
        job = _job_repo.update_job(job.job_id, status=JOB_RUNNING, started_at=_now_kst())

        # ── 5. Execute pipeline ───────────────────────────────────────────
        result_record, best_metrics = _run_pipeline(ds, req, selected)

        # ── 6. Optional promotion ─────────────────────────────────────────
        promoted = False
        if req.promote:
            try:
                _model_repo = get_model_version_repository()
                _model_repo.promote_to_production(result_record.model_name, result_record.version)
                promoted = True
                logger.info(
                    "Promoted to production: %s %s",
                    result_record.model_name,
                    result_record.version,
                )
            except Exception:
                logger.exception(
                    "Promotion failed for %s %s — job still succeeds",
                    result_record.model_name,
                    result_record.version,
                )

        # ── 7. Mark success ───────────────────────────────────────────────
        return _job_repo.update_job(
            job.job_id,
            status=JOB_SUCCESS,
            finished_at=_now_kst(),
            result_model_name=result_record.model_name,
            result_version=result_record.version,
            metrics_summary={
                "primary_metric": best_metrics.primary_metric,
                "primary_value": best_metrics.primary_value,
                "all_metrics": dict(best_metrics.metrics),
                "promoted": promoted,
            },
        )

    except Exception as exc:
        logger.exception("Training job %s failed: %s", job.job_id, exc)
        return _job_repo.update_job(
            job.job_id,
            status=JOB_FAILED,
            finished_at=_now_kst(),
            error_message=f"{type(exc).__name__}: {exc}",
        )


def list_training_jobs() -> list[TrainingJobRecord]:
    """Return all training jobs, newest first."""
    return get_training_job_repository().list_all(newest_first=True)


def get_training_job(job_id: str) -> TrainingJobRecord | None:
    """Return a single training job by ID, or None if not found."""
    return get_training_job_repository().get_by_id(job_id)


__all__ = [
    "DatasetNotFoundError",
    "ModelSelectionValidationError",
    "get_training_job",
    "list_training_jobs",
    "run_training_job",
]
