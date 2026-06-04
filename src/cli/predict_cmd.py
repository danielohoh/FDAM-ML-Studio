"""Typer commands for single-record and batch prediction.

This module is a thin wrapper around the service-layer functions in
:mod:`src.serving.predictor` and :mod:`src.serving.batch_predictor`.
It is intentionally limited to:

1. CLI argument parsing (Typer options).
2. Light input validation (mutually exclusive ``--input-json`` /
   ``--input-json-file``; JSON decoding errors).
3. Calling the service function.
4. Formatting the output for the terminal (JSON for single predictions,
   a short summary for batch predictions).

Commands registered:

* ``predict``       — run inference on a single feature dict supplied via
                      ``--input-json`` or ``--input-json-file``.
* ``predict-batch`` — run inference over a CSV file and optionally save
                      the result CSV.

Usage::

    from src.cli.predict_cmd import register
    register(app)  # ``app`` is a ``typer.Typer`` instance
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import typer

from src.serving.batch_predictor import predict_batch
from src.serving.predictor import FDAMPredictionError, predict_single


# ─── predict (single record) ─────────────────────────────────────────────
def predict(
    model_name: Annotated[
        str,
        typer.Option("--model-name", help="Registered model name."),
    ],
    version: Annotated[
        str | None,
        typer.Option("--version", help="Model version. Uses production if omitted."),
    ] = None,
    input_json: Annotated[
        str | None,
        typer.Option("--input-json", help="Input features as a JSON string."),
    ] = None,
    input_json_file: Annotated[
        Path | None,
        typer.Option(
            "--input-json-file",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            help="Path to a JSON file containing input features.",
        ),
    ] = None,
    threshold: Annotated[
        float | None,
        typer.Option("--threshold", help="Override classification threshold."),
    ] = None,
    no_log: Annotated[
        bool,
        typer.Option("--no-log", help="Disable prediction logging."),
    ] = False,
) -> None:
    """Run single-record inference against a registered model."""
    # ── Mutually exclusive input source ──────────────────────────────────
    if (input_json is None and input_json_file is None) or (
        input_json is not None and input_json_file is not None
    ):
        typer.echo(
            "Error: Provide exactly one of --input-json or --input-json-file.",
            err=True,
        )
        raise typer.Exit(1)

    # ── Load + parse payload ─────────────────────────────────────────────
    try:
        if input_json_file is not None:
            payload = json.loads(
                Path(input_json_file).read_text(encoding="utf-8")
            )
        else:
            assert input_json is not None  # narrowed by mutex guard above
            payload = json.loads(input_json)
    except json.JSONDecodeError as exc:
        typer.echo(f"Error: Invalid JSON input — {exc}.", err=True)
        raise typer.Exit(1) from exc

    # ── Call service ─────────────────────────────────────────────────────
    try:
        result = predict_single(
            model_name,
            payload,
            version=version,
            threshold=threshold,
            log=not no_log,
            caller="cli",
        )
    except FDAMPredictionError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc

    # ── Format output ────────────────────────────────────────────────────
    output: dict[str, Any] = {
        "model_name": result.model_name,
        "version": result.version,
        "prediction": result.prediction,
        "prediction_label": result.prediction_label,
        "probability": result.probability,
        "score": result.score,
        "latency_ms": result.latency_ms,
    }
    if result.warnings:
        output["warnings"] = result.warnings
    typer.echo(json.dumps(output, ensure_ascii=False, indent=2))


# ─── predict-batch ───────────────────────────────────────────────────────
def predict_batch_cmd(
    model_name: Annotated[
        str,
        typer.Option("--model-name", help="Registered model name."),
    ],
    input_csv: Annotated[
        Path,
        typer.Option(
            "--input-csv",
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            resolve_path=True,
            help="Path to the input CSV file.",
        ),
    ],
    version: Annotated[
        str | None,
        typer.Option("--version", help="Model version. Uses production if omitted."),
    ] = None,
    output_csv: Annotated[
        Path | None,
        typer.Option("--output-csv", help="Path to save the result CSV."),
    ] = None,
    save_output: Annotated[
        bool,
        typer.Option(
            "--save-output/--no-save-output",
            help="Save result CSV to outputs/predictions/.",
        ),
    ] = False,
) -> None:
    """Run batch inference from a CSV file."""
    # ── Derive effective save flags ──────────────────────────────────────
    effective_save = save_output or (output_csv is not None)
    effective_output_dir = output_csv.parent if output_csv is not None else None

    # ── Call service ─────────────────────────────────────────────────────
    try:
        result = predict_batch(
            model_name,
            input_csv,
            version=version,
            save_output=effective_save,
            output_dir=effective_output_dir,
            log=True,
            caller="cli",
        )
    except FDAMPredictionError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1) from exc

    # ── Summary message ──────────────────────────────────────────────────
    typer.echo("✅ Batch prediction complete.")
    typer.echo(f"   Rows predicted : {result.n_rows}")
    typer.echo(f"   Model          : {result.model_name} {result.version}")
    typer.echo(f"   Output saved   : {result.output_path or 'N/A'}")

    # ── Optional rename to user-specified path ───────────────────────────
    if (
        output_csv is not None
        and result.output_path is not None
        and Path(result.output_path).name != output_csv.name
    ):
        Path(result.output_path).rename(output_csv)
        typer.echo(f"   Renamed to    : {output_csv}")


# ─── Registration ────────────────────────────────────────────────────────
def register(app: typer.Typer) -> None:
    """Register prediction commands on the given Typer application."""
    app.command(name="predict")(predict)
    app.command(name="predict-batch")(predict_batch_cmd)


__all__ = ["predict", "predict_batch_cmd", "register"]
