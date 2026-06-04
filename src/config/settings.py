"""Application settings for FDAM ML Studio.

Loads from environment variables and `.env` (in that priority order). All
field names are UPPERCASE to match the public API documented in
docs/spec.md section 30 and the verification criteria for Phase 1-A.

Verification:
    >>> from src.config.settings import get_settings
    >>> s = get_settings()
    >>> s.APP_NAME
    'FDAM ML Studio'
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly typed application settings.

    Sources, highest to lowest priority:
      1. Process environment variables (``os.environ``)
      2. ``.env`` file in the current working directory
      3. Defaults defined on each field below
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_ignore_empty=True,
    )

    # ── Application identity ───────────────────────────────────────────
    APP_ENV: str = Field(default="local", description="Deployment environment label.")
    APP_NAME: str = Field(default="FDAM ML Studio", description="Human-readable app name.")

    # ── Storage paths ──────────────────────────────────────────────────
    DATA_DIR: Path = Field(default=Path("./data"), description="Input CSV storage root.")
    MODEL_DIR: Path = Field(default=Path("./models"), description="Trained model artifacts root.")
    METADATA_DIR: Path = Field(
        default=Path("./metadata"),
        description="JSON-based registries (datasets/jobs/models/predictions).",
    )
    OUTPUT_DIR: Path = Field(
        default=Path("./outputs"),
        description="Per-run reports and prediction CSVs.",
    )

    # ── API authentication ─────────────────────────────────────────────
    ENABLE_API_AUTH: bool = Field(
        default=False,
        description="When True, all API endpoints require X-API-Key header.",
    )
    FDAM_ML_API_KEY: str = Field(
        default="dev-secret-key",
        description="API key for header-based authentication.",
        repr=False,  # never include in repr() / logs
    )

    # ── CORS ──────────────────────────────────────────────────────────
    CORS_ORIGINS: str = Field(
        default="http://localhost:5173,http://localhost:3000",
        description="Comma-separated allowed CORS origins for the FastAPI app.",
    )

    # ── ML defaults ───────────────────────────────────────────────────
    DEFAULT_RANDOM_STATE: int = Field(
        default=42,
        ge=0,
        description="Default seed for splitters, samplers, and trainers.",
    )
    MAX_UPLOAD_SIZE_MB: int = Field(
        default=100,
        gt=0,
        description="Maximum CSV upload size in megabytes.",
    )

    # ── CSV encoding ──────────────────────────────────────────────────
    DEFAULT_ENCODING: str = Field(default="utf-8", description="Primary CSV decoding.")
    FALLBACK_ENCODING: str = Field(
        default="cp949",
        description="Fallback decoding for Korean-locale CSVs.",
    )

    # ── Storage backend (Phase 4) ──────────────────────────────────────
    STORAGE_BACKEND: str = Field(
        default="json",
        description=(
            "Metadata storage backend. "
            "'json' = local JSON/JSONL files (default, Phase 1-3 behaviour). "
            "'postgres' = PostgreSQL via SQLAlchemy (Phase 4+)."
        ),
    )
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./fdam_ml_dev.db",
        description=(
            "SQLAlchemy async database URL. "
            "Default is a local SQLite file for development/testing. "
            "For PostgreSQL: postgresql+asyncpg://user:pass@host:5432/dbname"
        ),
    )
    SYNC_DATABASE_URL: str = Field(
        default="sqlite:///./fdam_ml_dev.db",
        description=(
            "SQLAlchemy synchronous database URL used by the Repository layer. "
            "Must match DATABASE_URL but with a sync driver: "
            "'sqlite:///' for SQLite, 'postgresql+psycopg2://' for PostgreSQL. "
            "Default is a local SQLite file for development/testing."
        ),
    )
    TEST_DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///:memory:",
        description=(
            "SQLAlchemy async database URL used by the test suite. "
            "Defaults to in-memory SQLite so no external DB is needed."
        ),
    )
    TEST_SYNC_DATABASE_URL: str = Field(
        default="sqlite:///:memory:",
        description=(
            "SQLAlchemy synchronous database URL used by the Repository test suite. "
            "Defaults to in-memory SQLite so no external DB is needed."
        ),
    )

    # ── Validators ────────────────────────────────────────────────────
    @field_validator("DATA_DIR", "MODEL_DIR", "METADATA_DIR", "OUTPUT_DIR", mode="after")
    @classmethod
    def _resolve_path(cls, v: Path) -> Path:
        """Resolve relative paths against the current working directory.

        Resolved at instantiation time (not at class-definition time) so that
        test fixtures and Docker runtimes that change CWD still see correct paths.
        """
        return v.expanduser().resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a memoized Settings instance.

    Call ``get_settings.cache_clear()`` in tests to force re-instantiation
    after mutating environment variables.
    """
    return Settings()


__all__ = ["Settings", "get_settings"]
