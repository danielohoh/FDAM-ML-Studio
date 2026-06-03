"""Smoke tests for src/config/settings.py and src/config/constants.py.

These tests lock down the Phase 1-A verification criteria:
  1. `get_settings().APP_NAME == "FDAM ML Studio"`
  2. `SUPPORTED_TASKS == ["classification", "regression", "anomaly"]`
  3. `get_settings()` is memoized (lru_cache singleton).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from src.config.constants import (
    SUPPORTED_TASKS,
    TASK_ANOMALY,
    TASK_CLASSIFICATION,
    TASK_REGRESSION,
)
from src.config.settings import Settings, get_settings


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Ensure each test sees a fresh Settings instance."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_settings_loads_with_defaults():
    """get_settings() returns a Settings with the expected default APP_NAME."""
    s = get_settings()
    assert isinstance(s, Settings)
    assert s.APP_NAME == "FDAM ML Studio"
    assert s.APP_ENV == "local"
    assert s.ENABLE_API_AUTH is False
    assert s.DEFAULT_RANDOM_STATE == 42
    assert s.MAX_UPLOAD_SIZE_MB == 100
    assert s.DEFAULT_ENCODING == "utf-8"
    assert s.FALLBACK_ENCODING == "cp949"
    assert isinstance(s.DATA_DIR, Path)
    assert isinstance(s.MODEL_DIR, Path)
    assert isinstance(s.METADATA_DIR, Path)
    assert isinstance(s.OUTPUT_DIR, Path)


def test_settings_singleton_behavior():
    """get_settings() returns the same instance on repeated calls (lru_cache)."""
    first = get_settings()
    second = get_settings()
    assert first is second


def test_constants_supported_tasks_order_and_membership():
    """SUPPORTED_TASKS contains exactly the three MVP task types in spec order."""
    assert SUPPORTED_TASKS == [TASK_CLASSIFICATION, TASK_REGRESSION, TASK_ANOMALY]
    assert "clustering" not in SUPPORTED_TASKS
    assert len(SUPPORTED_TASKS) == 3
