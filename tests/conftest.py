"""Shared pytest fixtures for the Phase 3 test suite."""

from __future__ import annotations

import os

import pytest

from tests.fixtures.fake_adapter import FakeAdapter
from tests.fixtures.fake_judge import FakeJudge


@pytest.fixture()
def fake_storage_dir(tmp_path):
    """Temporary directory for JSON storage.

    Tests that exercise storage must pass this path to RunStore, SuiteStore,
    and ModelRegistry so they do not write to the real ``storage/`` directory.
    """
    storage = tmp_path / "storage"
    storage.mkdir()
    return storage


@pytest.fixture()
def fake_adapter():
    """Return a FakeAdapter instance with default canned response."""
    return FakeAdapter()


@pytest.fixture()
def fake_judge():
    """Return a FakeJudge instance that always passes with score 1.0."""
    return FakeJudge(score=1.0, passed=True)


@pytest.fixture()
def test_db_url():
    """Return TEST_DATABASE_URL from the environment.

    Skips the test if the variable is not set, so db-integration tests are
    only executed when a real database is available.
    """
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set — skipping database integration test")
    return url


@pytest.fixture()
def test_redis_url():
    """Return a Redis URL using database 1 to isolate test traffic.

    Falls back to redis://localhost:6379/1 when REDIS_URL is not configured.
    """
    base = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    # Always use db /1 for tests to avoid polluting production data.
    parts = base.rstrip("/").rsplit("/", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return f"{parts[0]}/1"
    return f"{base.rstrip('/')}/1"
