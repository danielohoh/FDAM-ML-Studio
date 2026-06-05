from __future__ import annotations

import json
from typing import Annotated

import typer

from src.repositories import get_model_version_repository


def list_models_cmd() -> None:
    repo = get_model_version_repository()
    records = repo.list_all()
    if not records:
        typer.echo("No models registered.")
        return
    header = f"{'model_name':<25} {'version':<8} {'task':<16} {'algorithm':<25} {'status':<12} {'primary_metric':<16} {'primary_value':>13}  {'created_at'}"
    typer.echo(header)
    typer.echo("─" * len(header))
    for r in records:
        typer.echo(
            f"{r.model_name:<25} {r.version:<8} {r.task:<16} {r.algorithm:<25} {r.status:<12} {r.primary_metric:<16} {r.primary_value:>13.4f}  {r.created_at}"
        )


def list_versions_cmd(
    model_name: Annotated[str, typer.Argument(help="Model name to list versions for.")]
) -> None:
    repo = get_model_version_repository()
    records = repo.list_by_name(model_name)
    if not records:
        typer.echo(f"No versions found for model '{model_name}'.")
        return
    header = f"{'model_name':<25} {'version':<8} {'task':<16} {'algorithm':<25} {'status':<12} {'primary_metric':<16} {'primary_value':>13}  {'created_at'}"
    typer.echo(header)
    typer.echo("─" * len(header))
    for r in records:
        typer.echo(
            f"{r.model_name:<25} {r.version:<8} {r.task:<16} {r.algorithm:<25} {r.status:<12} {r.primary_metric:<16} {r.primary_value:>13.4f}  {r.created_at}"
        )


def show_model_cmd(
    model_name: Annotated[str, typer.Argument(help="Model name.")],
    version: Annotated[str, typer.Argument(help="Version string (e.g. v1).")],
) -> None:
    repo = get_model_version_repository()
    rec = repo.get_by_name_version(model_name, version)
    if rec is None:
        typer.echo(f"Model '{model_name}' version '{version}' not found.", err=True)
        raise typer.Exit(1)
    typer.echo(f"Model: {rec.model_name}  Version: {rec.version}")
    typer.echo("─" * 41)
    typer.echo(f"{'task':<16}: {rec.task}")
    typer.echo(f"{'algorithm':<16}: {rec.algorithm}")
    typer.echo(f"{'status':<16}: {rec.status}")
    typer.echo(f"{'primary_metric':<16}: {rec.primary_metric}")
    typer.echo(f"{'primary_value':<16}: {rec.primary_value:.4f}")
    typer.echo(f"{'created_at':<16}: {rec.created_at}")
    typer.echo(f"{'model_dir':<16}: {rec.model_dir}")
    typer.echo(f"{'metrics':<16}: {json.dumps(rec.metrics, indent=2)}")


def promote_model_cmd(
    model_name: Annotated[str, typer.Argument(help="Model name.")],
    version: Annotated[str, typer.Argument(help="Version to promote to production.")],
) -> None:
    repo = get_model_version_repository()
    try:
        repo.promote_to_production(model_name, version)
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"✅ Promoted '{model_name}' {version} to production.")


def archive_model_cmd(
    model_name: Annotated[str, typer.Argument(help="Model name.")],
    version: Annotated[str, typer.Argument(help="Version to archive.")],
) -> None:
    repo = get_model_version_repository()
    try:
        repo.archive(model_name, version)
    except ValueError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(1) from e
    typer.echo(f"📦 Archived '{model_name}' {version}.")


def register(app: typer.Typer) -> None:
    app.command(name="list-models")(list_models_cmd)
    app.command(name="list-versions")(list_versions_cmd)
    app.command(name="show-model")(show_model_cmd)
    app.command(name="promote-model")(promote_model_cmd)
    app.command(name="archive-model")(archive_model_cmd)
