"""P3-007: Unit tests for the async database engine/session scaffold."""

from __future__ import annotations

import importlib

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.settings import Settings, get_settings


@pytest.fixture(autouse=True)
async def _reset_database_state():
    from app import database

    get_settings.cache_clear()
    database.reset_database_state()
    yield
    get_settings.cache_clear()
    await database.dispose_async_engine()


def test_database_module_is_safe_to_import_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_ENABLED", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    module = importlib.import_module("app.database")

    assert hasattr(module, "Base")
    assert callable(module.get_db)
    assert callable(module.get_async_engine)


def test_engine_and_session_factory_use_database_settings_from_env(monkeypatch):
    monkeypatch.setenv("DATABASE_ENABLED", "true")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/phase3_test",
    )
    monkeypatch.setenv("DATABASE_ECHO", "true")
    monkeypatch.setenv("DATABASE_POOL_SIZE", "7")
    monkeypatch.setenv("DATABASE_MAX_OVERFLOW", "11")
    monkeypatch.setenv("DATABASE_POOL_TIMEOUT_SECONDS", "19")
    monkeypatch.setenv("DATABASE_STATEMENT_TIMEOUT_MS", "45000")

    from app import database

    runtime_settings = Settings.from_env()
    engine = database.get_async_engine(runtime_settings)
    session_factory = database.get_session_factory(runtime_settings)

    assert engine.url.render_as_string(hide_password=False) == runtime_settings.database.url
    assert engine.echo is True
    assert engine.pool.size() == 7
    assert engine.pool._max_overflow == 11
    assert engine.pool._timeout == 19
    assert isinstance(session_factory, async_sessionmaker)
    assert session_factory.kw["expire_on_commit"] is False
    assert session_factory.kw["autoflush"] is False
    assert session_factory.class_ is AsyncSession


@pytest.mark.asyncio
async def test_get_db_yields_async_session(monkeypatch):
    monkeypatch.setenv("DATABASE_ENABLED", "true")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/phase3_test",
    )

    from app import database

    runtime_settings = Settings.from_env()
    database.get_session_factory(runtime_settings)

    dependency = database.get_db()
    session = await anext(dependency)

    assert isinstance(session, AsyncSession)

    await dependency.aclose()
