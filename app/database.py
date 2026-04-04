"""Async SQLAlchemy database scaffold for Phase 3.

This module is intentionally lazy: importing it must not require a live
database or create network connections. Engine and session factory creation
only happens when the getter functions are called.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncAttrs,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.settings import Settings, get_settings


class Base(AsyncAttrs, DeclarativeBase):
    """Declarative base for future ORM entities."""


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_engine_signature: tuple[object, ...] | None = None


def _database_signature(runtime_settings: Settings) -> tuple[object, ...]:
    database = runtime_settings.database
    return (
        database.url,
        database.echo,
        database.pool_size,
        database.max_overflow,
        database.pool_pre_ping,
        database.pool_timeout_seconds,
        database.statement_timeout_ms,
    )


def _engine_kwargs(runtime_settings: Settings) -> dict[str, Any]:
    database = runtime_settings.database
    kwargs: dict[str, Any] = {
        "echo": database.echo,
        "pool_pre_ping": database.pool_pre_ping,
    }

    url = database.url or ""
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"timeout": database.pool_timeout_seconds}
        return kwargs

    kwargs.update(
        pool_size=database.pool_size,
        max_overflow=database.max_overflow,
        pool_timeout=database.pool_timeout_seconds,
        connect_args={
            "server_settings": {
                "statement_timeout": str(database.statement_timeout_ms),
            }
        },
    )
    return kwargs


def create_async_engine_from_settings(
    runtime_settings: Settings | None = None,
) -> AsyncEngine:
    """Create a new async engine from the configured database settings."""

    resolved_settings = runtime_settings or get_settings()
    database = resolved_settings.database
    if not database.url:
        raise RuntimeError(
            "DATABASE_URL is not configured. Set DATABASE_URL before creating the async engine."
        )

    return create_async_engine(
        database.url,
        **_engine_kwargs(resolved_settings),
    )


def get_async_engine(runtime_settings: Settings | None = None) -> AsyncEngine:
    """Return a cached async engine for the current database configuration."""

    global _engine, _engine_signature

    resolved_settings = runtime_settings or get_settings()
    signature = _database_signature(resolved_settings)
    if _engine is None or _engine_signature != signature:
        _engine = create_async_engine_from_settings(resolved_settings)
        _engine_signature = signature

    return _engine


def get_session_factory(
    runtime_settings: Settings | None = None,
) -> async_sessionmaker[AsyncSession]:
    """Return a cached async session factory bound to the active engine."""

    global _session_factory

    resolved_settings = runtime_settings or get_settings()
    signature = _database_signature(resolved_settings)
    if _session_factory is None or _engine_signature != signature:
        engine = get_async_engine(resolved_settings)
        _session_factory = async_sessionmaker(
            bind=engine,
            class_=AsyncSession,
            autoflush=False,
            expire_on_commit=False,
        )

    return _session_factory


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields an async database session."""

    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session


async def dispose_async_engine() -> None:
    """Dispose the cached engine and clear cached session state."""

    global _engine, _session_factory, _engine_signature

    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None
    _engine_signature = None


def reset_database_state() -> None:
    """Clear cached engine/session references for task-scoped tests."""

    global _engine, _session_factory, _engine_signature

    _engine = None
    _session_factory = None
    _engine_signature = None


from contextlib import asynccontextmanager


@asynccontextmanager
async def get_db_context():
    """Async context manager yielding a database session (non-FastAPI usage)."""
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session
