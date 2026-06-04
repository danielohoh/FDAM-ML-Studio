"""Phase 2-A tests for the FastAPI app: health endpoint + auth dependency.

Test strategy mirrors test_cli.py:
- ``_clear_settings_cache`` autouse fixture forces fresh Settings per test.
- Each test builds a fresh app via ``create_app()`` AFTER mutating env, so
  the new Settings values are picked up.
- All tests use the synchronous ``fastapi.testclient.TestClient`` (no
  pytest-asyncio required).
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.api.main import create_app
from src.config.constants import APP_VERSION
from src.config.settings import get_settings

# ── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clear_settings_cache():
    """Force a fresh Settings instance for every test (same pattern as test_config.py)."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    """Default client — ENABLE_API_AUTH defaults to False."""
    return TestClient(create_app())


@pytest.fixture
def client_auth_enabled(monkeypatch) -> TestClient:
    """Client with authentication enabled and a fixed API key."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    return TestClient(create_app())


def _build_protected_app():
    """Build a fresh app with one auth-protected probe endpoint.

    Used to test ``verify_api_key`` without waiting for Phase 2-B business routes.
    """
    from fastapi import Depends

    from src.api.dependencies import verify_api_key

    protected_app = create_app()

    @protected_app.get("/__protected__", dependencies=[Depends(verify_api_key)])
    async def _protected():
        return {"ok": True}

    return protected_app


# ── /health endpoint ─────────────────────────────────────────────────────────


def test_health_returns_200(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200


def test_health_response_schema(client: TestClient) -> None:
    r = client.get("/health")
    body = r.json()
    assert body["success"] is True
    assert body["message"] == "OK"
    data = body["data"]
    assert data["status"] == "ok"
    assert data["app_name"] == "FDAM ML Studio"
    assert data["version"] == APP_VERSION
    assert data["environment"] == "local"


def test_health_no_auth_required(client_auth_enabled: TestClient) -> None:
    """Even when auth is enabled globally, /health must remain open (no X-API-Key)."""
    r = client_auth_enabled.get("/health")
    assert r.status_code == 200


# ── verify_api_key dependency ────────────────────────────────────────────────


def test_auth_disabled_no_key_passes(monkeypatch) -> None:
    """ENABLE_API_AUTH=false → protected route accessible without any key."""
    monkeypatch.setenv("ENABLE_API_AUTH", "false")
    get_settings.cache_clear()
    c = TestClient(_build_protected_app())
    r = c.get("/__protected__")
    assert r.status_code == 200


def test_auth_enabled_valid_key_passes(monkeypatch) -> None:
    """ENABLE_API_AUTH=true + correct X-API-Key → 200."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    c = TestClient(_build_protected_app())
    r = c.get("/__protected__", headers={"X-API-Key": "test-key-123"})
    assert r.status_code == 200


def test_auth_enabled_missing_key_returns_401(monkeypatch) -> None:
    """ENABLE_API_AUTH=true + no header → 401 with WWW-Authenticate and envelope."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    c = TestClient(_build_protected_app())
    r = c.get("/__protected__")
    assert r.status_code == 401
    assert r.headers.get("WWW-Authenticate") == "APIKey"
    body = r.json()
    assert body["success"] is False
    assert "X-API-Key" in body["message"]


def test_auth_enabled_wrong_key_returns_401(monkeypatch) -> None:
    """ENABLE_API_AUTH=true + wrong key → 401 with envelope."""
    monkeypatch.setenv("ENABLE_API_AUTH", "true")
    monkeypatch.setenv("FDAM_ML_API_KEY", "test-key-123")
    get_settings.cache_clear()
    c = TestClient(_build_protected_app())
    r = c.get("/__protected__", headers={"X-API-Key": "wrong-key"})
    assert r.status_code == 401
    body = r.json()
    assert body["success"] is False
    assert body["message"] == "Invalid API key"


# ── OpenAPI / Docs ────────────────────────────────────────────────────────────


def test_docs_accessible(client: TestClient) -> None:
    r = client.get("/docs")
    assert r.status_code == 200


def test_openapi_accessible(client: TestClient) -> None:
    r = client.get("/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert spec["info"]["title"] == "FDAM ML Studio API"
    assert spec["info"]["version"] == APP_VERSION
    assert "/health" in spec["paths"]
