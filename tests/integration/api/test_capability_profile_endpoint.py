"""P3-052 – Integration tests for adversarial capability-profile endpoints.

Uses the same dependency-override pattern as other route tests:
  - DB session is mocked (AsyncMock)
  - get_current_org returns a SimpleNamespace with id
  - Celery task is patched to run inline / return a predictable result
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


# ---------------------------------------------------------------------------
# Shared test context manager (mirrors test_run_endpoints_v1.py pattern)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _test_app(*, org_id: str = "org-adv-test"):
    from api.main import app
    from api.deps import get_current_org, get_current_user
    from app.database import get_db

    session = MagicMock(name="db_session")
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    # execute() must return an async-compatible mock
    execute_result = MagicMock()
    execute_result.scalar_one_or_none.return_value = None
    execute_result.scalars.return_value.all.return_value = []
    session.execute = AsyncMock(return_value=execute_result)

    async def _override_db():
        yield session

    async def _override_current_org():
        return SimpleNamespace(id=org_id)

    async def _override_current_user():
        return ClerkClaims(user_id="user_1", org_id="ext_org", email="a@b.com")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_org] = _override_current_org
    app.dependency_overrides[get_current_user] = _override_current_user
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_org, None)
        app.dependency_overrides.pop(get_current_user, None)


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# POST /api/v1/adversarial/capability-profile
# ---------------------------------------------------------------------------


class TestSubmitCapabilityProfile:
    def test_returns_202_with_profile_data(self):
        async def _test():
            async with _test_app() as client:
                resp = await client.post(
                    "/api/v1/adversarial/capability-profile",
                    json={"model_name": "gpt-4", "domain": "reasoning"},
                )
            assert resp.status_code == 202
            data = resp.json()
            assert "ceiling_level" in data
            assert "interpretation" in data
            assert data["model_name"] == "gpt-4"
            assert data["domain"] == "reasoning"

        _run(_test())

    def test_accepts_optional_run_id(self):
        async def _test():
            async with _test_app() as client:
                resp = await client.post(
                    "/api/v1/adversarial/capability-profile",
                    json={"model_name": "claude-3", "domain": "coding", "run_id": "run-xyz"},
                )
            assert resp.status_code == 202
            data = resp.json()
            assert data["model_name"] == "claude-3"

        _run(_test())

    def test_passing_rate_is_float_in_range(self):
        async def _test():
            async with _test_app() as client:
                resp = await client.post(
                    "/api/v1/adversarial/capability-profile",
                    json={"model_name": "m", "domain": "d"},
                )
            assert resp.status_code == 202
            data = resp.json()
            assert 0.0 <= data["passing_rate_at_ceiling"] <= 1.0
            assert 0.0 <= data["passing_rate_above_ceiling"] <= 1.0

        _run(_test())


# ---------------------------------------------------------------------------
# GET /api/v1/adversarial/capability-profile/{record_id}
# ---------------------------------------------------------------------------


class TestGetCapabilityProfile:
    def test_returns_404_when_not_found(self):
        async def _test():
            async with _test_app() as client:
                resp = await client.get("/api/v1/adversarial/capability-profile/nonexistent-id")
            assert resp.status_code == 404

        _run(_test())

    def test_returns_stored_profile_when_found(self):
        from datetime import datetime, timezone

        mock_row = SimpleNamespace(
            id="rec-001",
            org_id="org-adv-test",
            model_name="gpt-4",
            domain="reasoning",
            ceiling_level=7,
            passing_rate_at_ceiling=0.8,
            passing_rate_above_ceiling=0.3,
            total_probes=35,
            interpretation="Strong capability at level 7.",
            created_at=datetime(2026, 4, 3, tzinfo=timezone.utc),
        )

        async def _test():
            async with _test_app() as client:
                # Patch the DB execute to return our mock row
                from api.main import app
                from app.database import get_db

                execute_result = MagicMock()
                execute_result.scalar_one_or_none.return_value = mock_row
                session = MagicMock()
                session.execute = AsyncMock(return_value=execute_result)

                async def _db_with_row():
                    yield session

                app.dependency_overrides[get_db] = _db_with_row
                resp = await client.get("/api/v1/adversarial/capability-profile/rec-001")

            assert resp.status_code == 200
            data = resp.json()
            assert data["id"] == "rec-001"
            assert data["ceiling_level"] == 7

        _run(_test())


# ---------------------------------------------------------------------------
# GET /api/v1/adversarial/capability-profile (list)
# ---------------------------------------------------------------------------


class TestListCapabilityProfiles:
    def test_returns_empty_list_when_no_profiles(self):
        async def _test():
            async with _test_app() as client:
                resp = await client.get("/api/v1/adversarial/capability-profile")
            assert resp.status_code == 200
            assert resp.json() == []

        _run(_test())
