"""SQLAlchemy async engine and session factory for FDAM ML Studio (Phase 4).

Usage::

    # FastAPI dependency injection (Phase 4-B+)
    from src.db.session import get_db_session
    from sqlalchemy.ext.asyncio import AsyncSession

    @router.get("/example")
    async def example(db: AsyncSession = Depends(get_db_session)):
        ...

    # Direct usage in scripts / migrations
    from src.db.session import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        result = await session.execute(...)

The engine is created lazily (on first import) from ``Settings.DATABASE_URL``.
In test environments, override ``Settings.TEST_DATABASE_URL`` or set the
``DATABASE_URL`` env var before importing this module.

Verification::

    >>> from src.db.session import engine, AsyncSessionLocal
    >>> engine is not None
    True
"""
from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config.settings import get_settings

if TYPE_CHECKING:
    pass

# ── Engine ───────────────────────────────────────────────────────────────────
# Created once at module-import time from the current Settings.DATABASE_URL.
# In tests, patch get_settings() or set DATABASE_URL before importing.
_settings = get_settings()

engine = create_async_engine(
    _settings.DATABASE_URL,
    # echo=True adds SQL statement logging — enable for debugging
    echo=False,
    # pool_pre_ping performs a lightweight health-check before each checkout,
    # catching stale connections without requiring a full reconnect.
    pool_pre_ping=True,
    # For SQLite, concurrent access from multiple async tasks requires
    # check_same_thread=False. PostgreSQL does not need this.
    connect_args={"check_same_thread": False} if "sqlite" in _settings.DATABASE_URL else {},
)

# ── Session factory ───────────────────────────────────────────────────────────
AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    # expire_on_commit=False: after a commit, ORM instances remain usable
    # without triggering an extra lazy-load. Recommended for FastAPI.
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


# ── FastAPI dependency ────────────────────────────────────────────────────────
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield one ``AsyncSession`` per request and close it on exit.

    Designed for FastAPI ``Depends(get_db_session)`` usage.  Rolls back on
    exception so callers do not need explicit rollback logic.

    Yields:
        An open :class:`~sqlalchemy.ext.asyncio.AsyncSession`.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


__all__ = ["AsyncSessionLocal", "engine", "get_db_session"]
