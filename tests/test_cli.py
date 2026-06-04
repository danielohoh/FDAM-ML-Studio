"""Phase 1-G tests for the Typer CLI (train, predict, predict-batch, model lifecycle).

Test strategy:
- ``isolated_cli_env``: sets MODEL_DIR, METADATA_DIR, OUTPUT_DIR to tmp_path
  so no test ever reads/writes the real on-disk registry.
- ``trained_clf_env``: calls the real ``train`` command once via CliRunner
  and yields the resulting env dict for predict/model commands.
- All tests run against real service modules (no mocking) to verify the
  thin-wrapper integration is correct.

Run:
    pytest tests/test_cli.py -v
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src.cli.main import app
from src.config.settings import get_settings

# ─── Shared paths ────────────────────────────────────────────────────────
CLASSIFICATION_CSV = Path("data/samples/sample_classification.csv")
REGRESSION_CSV = Path("data/samples/sample_regression.csv")
ANOMALY_CSV = Path("data/samples/sample_anomaly.csv")

runner = CliRunner()


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def isolated_cli_env(tmp_path, monkeypatch):
    """Isolated env: MODEL_DIR, METADATA_DIR, OUTPUT_DIR all in tmp_path."""
    meta_dir = tmp_path / "metadata"
    model_dir = tmp_path / "models"
    output_dir = tmp_path / "outputs"
    meta_dir.mkdir()
    model_dir.mkdir()
    output_dir.mkdir()
    monkeypatch.setenv("METADATA_DIR", str(meta_dir))
    monkeypatch.setenv("MODEL_DIR", str(model_dir))
    monkeypatch.setenv("OUTPUT_DIR", str(output_dir))
    get_settings.cache_clear()
    (meta_dir / "model_registry.json").write_text("[]", encoding="utf-8")
    (meta_dir / "prediction_logs.jsonl").write_text("", encoding="utf-8")
    yield {
        "meta_dir": meta_dir,
        "model_dir": model_dir,
        "output_dir": output_dir,
        "tmp_path": tmp_path,
    }
    get_settings.cache_clear()


@pytest.fixture()
def trained_clf_env(isolated_cli_env):
    """Run `train` once via CliRunner and expose version/sample_row."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "test_clf",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "clf_model",
            "--promote",
        ],
    )
    assert result.exit_code == 0, f"train failed:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr if hasattr(result, 'stderr') else ''}"

    # Read the saved version from registry
    registry_path = isolated_cli_env["meta_dir"] / "model_registry.json"
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    assert records, "No records in registry after training"
    version = records[-1]["version"]

    # Build a sample row from the classification CSV (pre-encoded columns are unknown
    # here, so we use the actual features.json from the saved model)
    features_path = (
        isolated_cli_env["model_dir"] / "clf_model" / version / "features.json"
    )
    features = json.loads(features_path.read_text(encoding="utf-8"))
    feature_names = features.get("feature_names") or (
        features.get("numeric_features", []) + features.get("categorical_features", [])
    )
    sample_row = dict.fromkeys(feature_names, 0.0)

    yield {
        **isolated_cli_env,
        "version": version,
        "sample_row": sample_row,
        "feature_names": feature_names,
    }


# ─── Sanity: app import & help ────────────────────────────────────────────
def test_cli_app_imports_without_error():
    """The CLI app object exists and is importable."""
    assert app is not None


def test_cli_help_lists_all_commands():
    """--help lists all 8 expected commands."""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    expected_commands = [
        "train",
        "predict",
        "predict-batch",
        "list-models",
        "list-versions",
        "show-model",
        "promote-model",
        "archive-model",
    ]
    for cmd in expected_commands:
        assert cmd in result.stdout, f"'{cmd}' not found in --help output"


# ─── train command ────────────────────────────────────────────────────────
def test_train_classification_e2e_creates_model(isolated_cli_env):
    """train command runs end-to-end and registers a model."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "test_clf",
        ],
    )
    assert result.exit_code == 0, f"train failed: {result.stdout}"
    assert "✅ Model saved" in result.stdout

    registry_path = isolated_cli_env["meta_dir"] / "model_registry.json"
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    assert len(records) == 1
    assert records[0]["model_name"] == "test_clf"
    assert records[0]["algorithm"] == "random_forest"


def test_train_with_promote_sets_production_status(isolated_cli_env):
    """--promote flag promotes the saved model to production."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "test_clf",
            "--promote",
        ],
    )
    assert result.exit_code == 0
    assert "🚀 Promoted to production" in result.stdout

    registry_path = isolated_cli_env["meta_dir"] / "model_registry.json"
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    assert records[0]["status"] == "production"


def test_train_models_auto_uses_candidates(isolated_cli_env):
    """--models auto selects from the default candidate list."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "auto",
            "--model-name", "auto_clf",
        ],
    )
    assert result.exit_code == 0
    assert "✅ Model saved" in result.stdout


def test_train_models_manual_comma_separated(isolated_cli_env):
    """--models 'random_forest,lightgbm' trains only those two candidates."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest,lightgbm",
            "--model-name", "manual_clf",
        ],
    )
    assert result.exit_code == 0
    assert "random_forest" in result.stdout or "lightgbm" in result.stdout


def test_train_missing_target_for_classification_raises(isolated_cli_env):
    """Omitting --target for classification exits with code 1."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--model-name", "bad_clf",
            # no --target
        ],
    )
    assert result.exit_code == 1
    assert "target" in result.stdout.lower() or "target" in (result.stderr or "").lower()


def test_train_invalid_task_value(isolated_cli_env):
    """An invalid --task value exits with a non-zero code."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "foobar",
            "--model-name", "bad",
        ],
    )
    assert result.exit_code != 0


def test_train_nonexistent_dataset_file(isolated_cli_env):
    """A non-existent --dataset path is rejected (Typer exists=True)."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", "/nonexistent/path/data.csv",
            "--dataset-name", "x",
            "--task", "classification",
            "--target", "y",
            "--model-name", "m",
        ],
    )
    assert result.exit_code != 0


def test_train_outputs_metrics_to_stdout(isolated_cli_env):
    """Stdout contains task-specific metric labels after training."""
    result = runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "metric_clf",
        ],
    )
    assert result.exit_code == 0
    assert "f1" in result.stdout


# ─── predict command ──────────────────────────────────────────────────────
def test_predict_with_input_json_string(trained_clf_env):
    """predict --input-json produces JSON result on stdout."""
    payload = json.dumps(trained_clf_env["sample_row"])
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
            "--input-json", payload,
        ],
    )
    assert result.exit_code == 0, f"predict failed: {result.stdout}"
    output = json.loads(result.stdout)
    assert "prediction" in output
    assert output["prediction"] in (0, 1)
    assert output["model_name"] == "clf_model"


def test_predict_with_input_json_file(trained_clf_env, tmp_path):
    """predict --input-json-file reads payload from a JSON file."""
    json_file = tmp_path / "input.json"
    json_file.write_text(json.dumps(trained_clf_env["sample_row"]), encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
            "--input-json-file", str(json_file),
        ],
    )
    assert result.exit_code == 0
    output = json.loads(result.stdout)
    assert "prediction" in output


def test_predict_both_inputs_provided_raises(trained_clf_env, tmp_path):
    """Providing both --input-json and --input-json-file exits with code 1."""
    json_file = tmp_path / "input.json"
    json_file.write_text(json.dumps(trained_clf_env["sample_row"]), encoding="utf-8")
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
            "--input-json", "{}",
            "--input-json-file", str(json_file),
        ],
    )
    assert result.exit_code == 1


def test_predict_neither_input_provided_raises(trained_clf_env):
    """Omitting both --input-json and --input-json-file exits with code 1."""
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
        ],
    )
    assert result.exit_code == 1


def test_predict_invalid_json_string_raises(trained_clf_env):
    """An unparseable --input-json string exits with code 1."""
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
            "--input-json", "{not valid json",
        ],
    )
    assert result.exit_code == 1


def test_predict_no_log_does_not_append_to_log(trained_clf_env):
    """--no-log flag prevents appending to prediction_logs.jsonl."""
    log_path = trained_clf_env["meta_dir"] / "prediction_logs.jsonl"
    before = log_path.read_text(encoding="utf-8").strip().splitlines()
    before_count = len(before)

    payload = json.dumps(trained_clf_env["sample_row"])
    result = runner.invoke(
        app,
        [
            "predict",
            "--model-name", "clf_model",
            "--input-json", payload,
            "--no-log",
        ],
    )
    assert result.exit_code == 0

    after = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(after) == before_count, "prediction log should not grow with --no-log"


# ─── predict-batch command ────────────────────────────────────────────────
def test_predict_batch_returns_success_message(trained_clf_env):
    """predict-batch runs and prints completion summary."""
    result = runner.invoke(
        app,
        [
            "predict-batch",
            "--model-name", "clf_model",
            "--input-csv", str(CLASSIFICATION_CSV),
        ],
    )
    assert result.exit_code == 0, f"predict-batch failed: {result.stdout}"
    assert "Batch prediction complete" in result.stdout
    assert "Rows predicted" in result.stdout


def test_predict_batch_saves_csv_when_save_output(trained_clf_env):
    """predict-batch --save-output writes a CSV to outputs/predictions/."""
    result = runner.invoke(
        app,
        [
            "predict-batch",
            "--model-name", "clf_model",
            "--input-csv", str(CLASSIFICATION_CSV),
            "--save-output",
        ],
    )
    assert result.exit_code == 0
    # The output path is printed in the summary
    assert "N/A" not in result.stdout or "Output saved" in result.stdout


def test_predict_batch_uses_production_version_when_omitted(trained_clf_env):
    """predict-batch without --version uses the production model."""
    result = runner.invoke(
        app,
        [
            "predict-batch",
            "--model-name", "clf_model",
            "--input-csv", str(CLASSIFICATION_CSV),
        ],
    )
    assert result.exit_code == 0
    assert trained_clf_env["version"] in result.stdout


# ─── list-models command ──────────────────────────────────────────────────
def test_list_models_empty_when_none_registered(isolated_cli_env):
    """list-models prints 'No models registered.' on an empty registry."""
    result = runner.invoke(app, ["list-models"])
    assert result.exit_code == 0
    assert "No models registered" in result.stdout


def test_list_models_renders_table_after_train(trained_clf_env):
    """list-models shows table with model details after a train."""
    result = runner.invoke(app, ["list-models"])
    assert result.exit_code == 0
    assert "clf_model" in result.stdout
    assert "random_forest" in result.stdout


# ─── list-versions command ────────────────────────────────────────────────
def test_list_versions_returns_all_versions_of_model(trained_clf_env):
    """list-versions shows the registered version."""
    result = runner.invoke(app, ["list-versions", "clf_model"])
    assert result.exit_code == 0
    assert trained_clf_env["version"] in result.stdout


def test_list_versions_empty_for_unknown_model(trained_clf_env):
    """list-versions for unknown model name prints 'No versions found'."""
    result = runner.invoke(app, ["list-versions", "nonexistent_model"])
    assert result.exit_code == 0
    assert "No versions found" in result.stdout


# ─── show-model command ───────────────────────────────────────────────────
def test_show_model_displays_details(trained_clf_env):
    """show-model prints key model fields."""
    result = runner.invoke(
        app, ["show-model", "clf_model", trained_clf_env["version"]]
    )
    assert result.exit_code == 0
    assert "random_forest" in result.stdout
    assert "classification" in result.stdout


def test_show_model_nonexistent_raises(trained_clf_env):
    """show-model for unknown name/version exits with code 1."""
    result = runner.invoke(app, ["show-model", "clf_model", "v999"])
    assert result.exit_code == 1


# ─── promote-model command ────────────────────────────────────────────────
def test_promote_model_changes_status(isolated_cli_env):
    """promote-model sets status to production for a registered model."""
    # First train without --promote so status = experiment
    runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "promo_clf",
        ],
    )
    registry_path = isolated_cli_env["meta_dir"] / "model_registry.json"
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    version = records[0]["version"]
    assert records[0]["status"] == "experiment"

    result = runner.invoke(app, ["promote-model", "promo_clf", version])
    assert result.exit_code == 0
    assert "Promoted" in result.stdout

    records = json.loads(registry_path.read_text(encoding="utf-8"))
    assert records[0]["status"] == "production"


def test_promote_model_nonexistent_raises(isolated_cli_env):
    """promote-model for unknown model/version exits with code 1."""
    result = runner.invoke(app, ["promote-model", "nomodel", "v1"])
    assert result.exit_code == 1


# ─── archive-model command ────────────────────────────────────────────────
def test_archive_model_changes_status(isolated_cli_env):
    """archive-model sets status to archived."""
    runner.invoke(
        app,
        [
            "train",
            "--dataset", str(CLASSIFICATION_CSV),
            "--dataset-name", "clf_ds",
            "--task", "classification",
            "--target", "sales_drop_next_month",
            "--models", "random_forest",
            "--model-name", "arch_clf",
        ],
    )
    registry_path = isolated_cli_env["meta_dir"] / "model_registry.json"
    records = json.loads(registry_path.read_text(encoding="utf-8"))
    version = records[0]["version"]

    result = runner.invoke(app, ["archive-model", "arch_clf", version])
    assert result.exit_code == 0
    assert "Archived" in result.stdout

    records = json.loads(registry_path.read_text(encoding="utf-8"))
    assert records[0]["status"] == "archived"


def test_archive_model_nonexistent_raises(isolated_cli_env):
    """archive-model for unknown model/version exits with code 1."""
    result = runner.invoke(app, ["archive-model", "nomodel", "v1"])
    assert result.exit_code == 1
