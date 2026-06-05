"""Typer command for training candidate models.

Thin CLI wrapper around the full training pipeline:

    load_csv → profile → register_dataset → clean → leakage_check →
    encode → split → select_models → train_all → evaluate →
    select_best_model → save_model → (optional) promote_to_production

No business logic lives here — only argument parsing, service-function
calls, and terminal output formatting.

Usage::

    from src.cli.train_cmd import register
    register(app)  # ``app`` is a ``typer.Typer`` instance
"""
from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from src.datasets.loader import (
    FDAMDatasetError,
    FDAMEmptyFileError,
    FDAMEncodingError,
    FDAMFileSizeError,
    load_csv,
)
from src.datasets.profiler import profile_dataset
from src.datasets.registry import register_dataset
from src.evaluation.evaluator import evaluate_model, select_best_model
from src.models.selector import ModelSelectionError, select_models
from src.models.trainer import train_all
from src.preprocessing.cleaner import clean_dataframe
from src.preprocessing.encoder import encode_categoricals
from src.preprocessing.feature_schema import FeatureSchema
from src.preprocessing.leakage_checker import check_leakage
from src.preprocessing.splitter import split_dataset
from src.registry.model_saver import save_model

_SUPPORTED_TASKS = ("classification", "regression", "anomaly")


def _default_metric(task: str) -> str:
    return {"classification": "f1", "regression": "rmse", "anomaly": "anomaly_ratio"}.get(
        task, "f1"
    )


def _print_metrics(task: str, metrics: dict) -> None:
    """Print task-specific metric summary to stdout."""
    if task == "classification":
        typer.echo(f"  f1        : {metrics.get('f1', 0.0):.4f}")
        typer.echo(f"  precision : {metrics.get('precision', 0.0):.4f}")
        typer.echo(f"  recall    : {metrics.get('recall', 0.0):.4f}")
        if "roc_auc" in metrics:
            typer.echo(f"  roc_auc   : {metrics['roc_auc']:.4f}")
    elif task == "regression":
        typer.echo(f"  rmse      : {metrics.get('rmse', 0.0):,.4f}")
        typer.echo(f"  mae       : {metrics.get('mae', 0.0):,.4f}")
        typer.echo(f"  r2        : {metrics.get('r2', 0.0):.4f}")
    else:
        ratio = metrics.get("anomaly_ratio", 0.0)
        count = metrics.get("anomaly_count", 0)
        typer.echo(f"  anomaly_ratio : {ratio:.4f}  ({ratio:.2%})")
        typer.echo(f"  anomaly_count : {count}")


def register(app: typer.Typer) -> None:
    """Register the ``train`` command on the root Typer app."""

    @app.command(name="train")
    def _train(
        dataset: Annotated[
            Path,
            typer.Option(
                "--dataset",
                exists=True,
                file_okay=True,
                dir_okay=False,
                readable=True,
                resolve_path=True,
                help="Path to the input CSV file.",
            ),
        ],
        dataset_name: Annotated[
            str,
            typer.Option("--dataset-name", help="Human-readable name for the dataset."),
        ],
        task: Annotated[
            str,
            typer.Option(
                "--task",
                help="Task type: classification, regression, or anomaly.",
            ),
        ],
        model_name: Annotated[
            str,
            typer.Option("--model-name", help="Name for the trained model."),
        ],
        target: Annotated[
            str | None,
            typer.Option(
                "--target",
                help="Target column name. Required for classification/regression.",
            ),
        ] = None,
        models: Annotated[
            str,
            typer.Option(
                "--models",
                help="'auto' or comma-separated model keys (e.g. 'random_forest,lightgbm').",
            ),
        ] = "auto",
        primary_metric: Annotated[
            str | None,
            typer.Option(
                "--primary-metric",
                help="Primary comparison metric. Uses task default if omitted.",
            ),
        ] = None,
        threshold: Annotated[
            float,
            typer.Option("--threshold", help="Classification decision threshold."),
        ] = 0.5,
        promote: Annotated[
            bool,
            typer.Option(
                "--promote/--no-promote",
                help="Promote best model to production after training.",
            ),
        ] = False,
    ) -> None:
        """Train candidate models on a CSV dataset and register the best one."""
        # ── 1. Validate task ─────────────────────────────────────────────────
        if task not in _SUPPORTED_TASKS:
            typer.echo(
                f"Error: --task must be one of {list(_SUPPORTED_TASKS)}, got '{task}'.",
                err=True,
            )
            raise typer.Exit(1)

        # ── 2. Validate target ───────────────────────────────────────────────
        if task in ("classification", "regression") and target is None:
            typer.echo(
                f"Error: --target is required for task '{task}'.",
                err=True,
            )
            raise typer.Exit(1)

        # ── 3. Load CSV ──────────────────────────────────────────────────────
        try:
            df = load_csv(dataset)
        except (
            FDAMDatasetError,
            FDAMEmptyFileError,
            FDAMEncodingError,
            FDAMFileSizeError,
            FileNotFoundError,
        ) as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from exc

        typer.echo(
            f"Loaded '{dataset.name}': {df.shape[0]} rows x {df.shape[1]} columns."
        )

        # ── 4. Profile ───────────────────────────────────────────────────────
        profile = profile_dataset(df)

        # ── 5. Register dataset (idempotent) ─────────────────────────────────
        try:
            ds_record = register_dataset(dataset, dataset_name, profile)
            typer.echo(f"Dataset registered: {ds_record.dataset_id}")
        except Exception:
            pass  # Non-fatal; continue even if registry write fails

        # ── 6. Clean ─────────────────────────────────────────────────────────
        clean_target = target if task != "anomaly" else None
        clean = clean_dataframe(df, profile, target=clean_target)

        # ── 7. Leakage check ─────────────────────────────────────────────────
        leakage = None
        if clean_target is not None:
            leakage = check_leakage(list(clean.df.columns), clean_target)
            for warning in leakage.warnings:
                typer.echo(f"⚠️  {warning}", err=True)

        # ── 8. Encode categoricals ───────────────────────────────────────────
        enc = encode_categoricals(clean.df, clean.categorical_cols)

        # ── 9. Split ─────────────────────────────────────────────────────────
        split = split_dataset(enc.df, clean.target_series, task)

        # ── 10. Select models ────────────────────────────────────────────────
        try:
            if models == "auto":
                model_keys = select_models(task, None)
            else:
                model_keys = select_models(
                    task, [m.strip() for m in models.split(",") if m.strip()]
                )
        except ModelSelectionError as exc:
            typer.echo(f"Error: {exc}", err=True)
            raise typer.Exit(1) from exc

        typer.echo(f"Training {len(model_keys)} candidate model(s): {model_keys}")

        # ── 11. Train all ────────────────────────────────────────────────────
        results = train_all(task, model_keys, split.X_train, split.y_train)
        successful = [r for r in results if r.success]

        for r in results:
            status = f"✓ {r.fit_time_sec:.2f}s" if r.success else f"✗ {r.error_message}"
            typer.echo(f"  [{r.model_key}] {status}")

        if not successful:
            typer.echo("Error: All model training attempts failed.", err=True)
            raise typer.Exit(1)

        # ── 12. Evaluate ─────────────────────────────────────────────────────
        metrics_list = []
        for r in successful:
            x_eval = split.X_test if split.X_test is not None and len(split.X_test) > 0 else split.X_train
            y_eval = split.y_test if task != "anomaly" else None
            m = evaluate_model(r.model, x_eval, y_eval, task, r.model_key, primary_metric)
            metrics_list.append(m)

        # ── 13. Select best model ────────────────────────────────────────────
        best_metrics = select_best_model(metrics_list, task, primary_metric)

        if best_metrics is None:
            # Anomaly: no auto-selection — take the first successful result
            typer.echo(
                "⚠️  Anomaly models require human review. "
                "Saving first successfully trained model.",
                err=True,
            )
            best_metrics = metrics_list[0]

        # ── 14. Locate best trained result ────────────────────────────────────
        best_trained = next(
            (r for r in successful if r.model_key == best_metrics.model_key),
            successful[0],
        )

        typer.echo(
            f"\nBest model: {best_trained.model_key}  "
            f"({primary_metric or _default_metric(task)}="
            f"{best_metrics.primary_value:.4f})"
        )
        _print_metrics(task, best_metrics.metrics)

        # ── 15. Build feature schema ──────────────────────────────────────────
        schema = FeatureSchema(
            numeric_features=clean.numeric_cols,
            categorical_features=clean.categorical_cols,
            excluded_features=clean.excluded_cols + clean.datetime_dropped,
            leakage_warnings=leakage.warnings if leakage is not None else [],
        )

        # ── 16. Save model ────────────────────────────────────────────────────
        record = save_model(
            best_trained.model,
            model_name,
            task,
            best_trained.model_key,
            best_metrics,
            schema,
            primary_metric or _default_metric(task),
            threshold=threshold,
            feature_names=list(enc.df.columns),
            target_series=clean.target_series,
        )

        typer.echo(f"\n✅ Model saved: {record.model_name} {record.version}")
        typer.echo(f"   Directory : {record.model_dir}")

        # ── 17. Optional promotion ────────────────────────────────────────────
        if promote:
            from src.repositories import get_model_version_repository
            get_model_version_repository().promote_to_production(model_name, record.version)
            typer.echo(f"🚀 Promoted to production: {model_name} {record.version}")


__all__ = ["register"]
