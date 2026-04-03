"""P3-029 – integration tests for RBAC enforcement on protected routes."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


def _run(coro):
    return asyncio.run(coro)


@asynccontextmanager
async def _test_app(*, org_id: str = "org_test", user_id: str = "user_1"):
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


def _membership(role: str, *, active: bool = True):
    return SimpleNamespace(role=role, is_active=active)


class TestRunCreateRBAC:
    @pytest.mark.parametrize("role", ["owner", "admin", "member"])
    def test_roles_allowed_to_create_runs(self, role: str):
        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership(role)),
                ),
                patch(
                    "api.routers.runs.UsageMeterService.ensure_within_plan",
                    new=AsyncMock(),
                ),
                patch(
                    "api.routers.runs.UsageMeterService.record_usage",
                    new=AsyncMock(),
                ),
                patch(
                    "app.repositories.run_repository.RunRepository.create",
                    new=AsyncMock(return_value=SimpleNamespace(status="PENDING")),
                ),
                patch("app.tasks.eval_tasks.run_evaluation_task.apply_async"),
                patch("uuid.uuid4", return_value=f"run-{role}"),
            ):
                async with _test_app(org_id="org_track_d", user_id="user_1") as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={
                            "model_type": "openai",
                            "model_name": "gpt-4o-mini",
                            "domain": "general",
                            "eval_mode": "balanced",
                        },
                    )

            assert resp.status_code == 202, resp.text

        _run(_test())

    def test_viewer_cannot_create_run(self):
        async def _test():
            with patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=_membership("viewer")),
            ):
                async with _test_app() as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4o-mini"},
                    )

            assert resp.status_code == 403
            assert "lacks permission 'run:create'" in resp.json()["detail"]

        _run(_test())


class TestRunReadRBAC:
    def test_viewer_can_read_run(self):
        async def _test():
            run = SimpleNamespace(
                run_id="run-viewer-1",
                status="PENDING",
                model_name="gpt-4o-mini",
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
                    new=AsyncMock(return_value=_membership("viewer")),
                ),
                patch(
                    "app.repositories.run_repository.RunRepository.get_by_run_id",
                    new=AsyncMock(return_value=run),
                ),
            ):
                async with _test_app() as client:
                    resp = await client.get("/api/v1/runs/run-viewer-1")

            assert resp.status_code == 200
            assert resp.json()["run_id"] == "run-viewer-1"

        _run(_test())

    def test_non_member_cannot_read_run(self):
        async def _test():
            with patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=None),
            ):
                async with _test_app() as client:
                    resp = await client.get("/api/v1/runs/run-blocked-1")

            assert resp.status_code == 403
            assert "active member" in resp.json()["detail"]

        _run(_test())
