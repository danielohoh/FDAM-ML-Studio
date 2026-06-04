"""FDAM ML Studio — Typer root CLI application.

Entry point:
    python -m src.cli.main <command> [options]

Commands registered:
    train          Train one or more candidate models on a CSV dataset.
    predict        Run single-record inference against a registered model.
    predict-batch  Run batch inference from a CSV file.
    list-models    List all registered models.
    list-versions  List versions for a specific model.
    show-model     Show full details of a model version.
    promote-model  Promote a model version to production.
    archive-model  Archive a model version.
"""
from __future__ import annotations

import importlib.metadata

import typer

from src.cli import model_cmd, predict_cmd, train_cmd

app = typer.Typer(
    name="fdam-ml",
    help="FDAM ML Studio — CSV-to-model training, prediction, and model lifecycle CLI.",
    no_args_is_help=True,
    pretty_exceptions_enable=False,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        try:
            version = importlib.metadata.version("fdam-ml-studio")
        except importlib.metadata.PackageNotFoundError:
            version = "0.1.0"
        typer.echo(f"fdam-ml-studio {version}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """FDAM ML Studio CLI."""


# Register subcommands from each command module
train_cmd.register(app)
predict_cmd.register(app)
model_cmd.register(app)


if __name__ == "__main__":
    app()
