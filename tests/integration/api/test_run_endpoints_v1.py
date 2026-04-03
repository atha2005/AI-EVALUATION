"""P3-022 – integration tests for DB-backed run endpoints.

These tests exercise the FastAPI request path with auth dependency overrides
and mocked repositories so route behavior can be verified without relying on
the environment's broken async sqlite driver.
"""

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


class TestCreateRun:
    def test_returns_202_with_run_id(self):
        async def _test():
            create_mock = AsyncMock(return_value=SimpleNamespace(status="PENDING"))
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership("member")),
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
                    new=create_mock,
                ),
                patch("app.tasks.eval_tasks.run_evaluation_task.apply_async") as apply_async_mock,
                patch("uuid.uuid4", return_value="run-123"),
            ):
                async with _test_app(org_id="org_123", user_id="user_1") as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={
                            "model_type": "openai",
                            "model_name": "gpt-4o-mini",
                            "domain": "general",
                            "eval_mode": "fast",
                        },
                    )

            assert resp.status_code == 202, resp.text
            body = resp.json()
            assert body["run_id"] == "run-123"
            assert body["status"] == "PENDING"
            assert body["queued"] is True
            assert body["org_id"] == "org_123"
            create_mock.assert_awaited_once_with(
                org_id="org_123",
                run_id="run-123",
                model_name="gpt-4o-mini",
                domain="general",
                eval_mode="fast",
                status="PENDING",
            )
            apply_async_mock.assert_called_once()

        _run(_test())

    def test_missing_membership_returns_403(self):
        async def _test():
            with patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=None),
            ):
                async with _test_app() as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4"},
                    )

            assert resp.status_code == 403
            assert "active member" in resp.json()["detail"]

        _run(_test())

    def test_viewer_role_cannot_create_run(self):
        async def _test():
            with patch(
                "app.repositories.membership_repository.MembershipRepository.get_member",
                new=AsyncMock(return_value=_membership("viewer")),
            ):
                async with _test_app() as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4"},
                    )

            assert resp.status_code == 403
            assert "lacks permission 'run:create'" in resp.json()["detail"]

        _run(_test())

    def test_run_creation_calls_repository_with_org_scope(self):
        async def _test():
            create_mock = AsyncMock(return_value=SimpleNamespace(status="PENDING"))
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership("admin")),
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
                    new=create_mock,
                ),
                patch("app.tasks.eval_tasks.run_evaluation_task.apply_async"),
                patch("uuid.uuid4", return_value="run-org-scope"),
            ):
                async with _test_app(org_id="org_scoped", user_id="admin_1") as client:
                    await client.post(
                        "/api/v1/runs",
                        json={
                            "model_type": "groq",
                            "model_name": "llama-3.3-70b",
                            "domain": "medical",
                            "eval_mode": "balanced",
                        },
                    )

            create_mock.assert_awaited_once_with(
                org_id="org_scoped",
                run_id="run-org-scope",
                model_name="llama-3.3-70b",
                domain="medical",
                eval_mode="balanced",
                status="PENDING",
            )

        _run(_test())


class TestGetRun:
    def test_returns_run_status(self):
        async def _test():
            run = SimpleNamespace(
                run_id="run-abc",
                status="PENDING",
                model_name="gpt-4o",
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
                async with _test_app(org_id="org_reader") as client:
                    resp = await client.get("/api/v1/runs/run-abc")

            assert resp.status_code == 200
            body = resp.json()
            assert body["run_id"] == "run-abc"
            assert body["status"] == "PENDING"
            assert body["model_name"] == "gpt-4o"

        _run(_test())

    def test_unknown_run_returns_404(self):
        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership("viewer")),
                ),
                patch(
                    "app.repositories.run_repository.RunRepository.get_by_run_id",
                    new=AsyncMock(return_value=None),
                ),
            ):
                async with _test_app() as client:
                    resp = await client.get("/api/v1/runs/nonexistent-run-id")

            assert resp.status_code == 404

        _run(_test())


class TestGetRunProgress:
    def test_returns_progress_fallback_when_no_redis(self):
        async def _test():
            run = SimpleNamespace(
                status="EXECUTING",
                metrics={},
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
                    resp = await client.get("/api/v1/runs/run-xyz/progress")

            assert resp.status_code == 200
            body = resp.json()
            assert body["run_id"] == "run-xyz"
            assert body["status"] == "EXECUTING"
            assert "percent" in body

        _run(_test())

    def test_complete_run_shows_100_percent_fallback(self):
        async def _test():
            run = SimpleNamespace(
                status="COMPLETE",
                metrics={"overall_score": 0.9},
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
                    resp = await client.get("/api/v1/runs/run-done/progress")

            assert resp.status_code == 200
            assert resp.json()["percent"] == 100.0

        _run(_test())
