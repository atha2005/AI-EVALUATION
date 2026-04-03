"""P3-027 – integration tests for organization-scoped run access."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


def _run(coro):
    return asyncio.run(coro)


@asynccontextmanager
async def _test_app(*, org_id: str, user_id: str):
    from api.main import app
    from api.deps import get_current_org, get_current_user
    from app.database import get_db
    session = MagicMock(name="db_session")
    session.commit = AsyncMock()

    async def _override_db():
        yield session

    async def _override_current_org():
        return SimpleNamespace(id=org_id)

    async def _override_current_user():
        return ClerkClaims(user_id=user_id, org_id="org_external", email="user@test.dev")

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


def _membership(role: str = "viewer"):
    return SimpleNamespace(role=role, is_active=True)


def test_cross_org_run_access_returns_404():
    async def _test():
        get_run_mock = AsyncMock(return_value=None)
        with (
            patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=_membership()),
            ),
            patch(
                "app.repositories.run_repository.RunRepository.get_by_run_id",
                new=get_run_mock,
            ),
        ):
            async with _test_app(org_id="org_two", user_id="user_2") as client:
                resp = await client.get("/api/v1/runs/run-owned-by-org-one")

        assert resp.status_code == 404
        get_run_mock.assert_awaited_once_with("org_two", "run-owned-by-org-one")

    _run(_test())


def test_cross_org_progress_access_returns_404():
    async def _test():
        get_run_mock = AsyncMock(return_value=None)
        with (
            patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=_membership()),
            ),
            patch(
                "app.repositories.run_repository.RunRepository.get_by_run_id",
                new=get_run_mock,
            ),
        ):
            async with _test_app(org_id="org_two", user_id="user_2") as client:
                resp = await client.get("/api/v1/runs/run-owned-by-org-one/progress")

        assert resp.status_code == 404
        get_run_mock.assert_awaited_once_with("org_two", "run-owned-by-org-one")

    _run(_test())


def test_same_org_can_access_own_run():
    async def _test():
        run = SimpleNamespace(
            run_id="run-same-org",
            status="PENDING",
            model_name="claude-3-haiku",
            domain="general",
            eval_mode="balanced",
            metrics={},
            error_message=None,
            created_at=SimpleNamespace(isoformat=lambda: "2026-04-03T00:00:00+00:00"),
            completed_at=None,
        )
        with (
            patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=_membership()),
            ),
            patch(
                "app.repositories.run_repository.RunRepository.get_by_run_id",
                new=AsyncMock(return_value=run),
            ),
        ):
            async with _test_app(org_id="org_one", user_id="user_1") as client:
                resp = await client.get("/api/v1/runs/run-same-org")

        assert resp.status_code == 200
        body = resp.json()
        assert body["run_id"] == "run-same-org"
        assert body["model_name"] == "claude-3-haiku"

    _run(_test())
