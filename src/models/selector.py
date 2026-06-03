"""Model selector: choose which models to train for a given task.

Supports two modes:

- **Auto** (``models=None``): returns the full default candidate list for
  the task, as defined in :mod:`src.config.constants`.
- **Manual** (``models=[...]``): validates every key against the supported
  list for the task and raises :class:`ModelSelectionError` for unknown keys.

Verification:
    >>> from src.models.selector import select_models
    >>> select_models("anomaly")
    ['isolation_forest', 'local_outlier_factor', 'one_class_svm']
"""
from __future__ import annotations

from src.config.constants import (
    ANOMALY_MODELS,
    CLASSIFICATION_MODELS,
    REGRESSION_MODELS,
    SUPPORTED_TASKS,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
)


# ─── Exceptions ──────────────────────────────────────────────────────────
class ModelSelectionError(Exception):
    """Raised when a model key is not supported for the requested task."""


# ─── Defaults ────────────────────────────────────────────────────────────
_TASK_DEFAULTS: dict[str, list[str]] = {
    TASK_CLASSIFICATION: CLASSIFICATION_MODELS,
    TASK_REGRESSION: REGRESSION_MODELS,
    TASK_ANOMALY: ANOMALY_MODELS,
}


# ─── Selector ────────────────────────────────────────────────────────────
def select_models(
    task: str,
    models: list[str] | None = None,
) -> list[str]:
    """Return the list of model keys to train for the given task.

    Args:
        task:   One of the supported task types (classification, regression,
                anomaly).
        models: Optional manual list of model keys.  When ``None`` (default),
                all default candidates for the task are returned.

    Returns:
        A list of model key strings, each valid for ``create_model(task, key)``.

    Raises:
        ModelSelectionError: ``task`` is unsupported, or a manual ``models``
                             entry is not in the supported list for the task.
    """
    if task not in SUPPORTED_TASKS:
        raise ModelSelectionError(
            f"Unsupported task '{task}'. Supported tasks: {SUPPORTED_TASKS}."
        )

    supported = _TASK_DEFAULTS[task]

    if models is None:
        return supported.copy()

    # ── Manual validation ────────────────────────────────────────────────
    invalid = [m for m in models if m not in supported]
    if invalid:
        raise ModelSelectionError(
            f"The following model key(s) are not supported for task '{task}': "
            f"{invalid}. Supported keys: {supported}."
        )

    return list(models)


__all__ = [
    "ModelSelectionError",
    "select_models",
]
