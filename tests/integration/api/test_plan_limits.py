"""P3-033 – integration tests for quota enforcement on API entrypoints."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims
from app.services.usage_meter import PlanLimitExceededError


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
            yield client, session
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_org, None)
        app.dependency_overrides.pop(get_current_user, None)


def _membership(role: str, *, active: bool = True):
    return SimpleNamespace(role=role, is_active=active)


class TestPlanLimits:
    def test_create_run_returns_402_when_eval_run_quota_is_exhausted(self):
        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership("admin")),
                ),
                patch(
                    "api.routers.runs.UsageMeterService.ensure_within_plan",
                    new=AsyncMock(
                        side_effect=PlanLimitExceededError(
                            plan="free",
                            metric="eval_runs",
                            limit=10,
                            used=10,
                            requested=1,
                            billing_period="2026-04",
                        )
                    ),
                ),
            ):
                async with _test_app() as (client, _session):
                    response = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4o-mini"},
                    )

            assert response.status_code == 402
            assert "eval_runs" in response.json()["detail"]

        _run(_test())

    def test_create_run_records_usage_after_successful_quota_check(self):
        async def _test():
            create_mock = AsyncMock(return_value=SimpleNamespace(status="PENDING"))
            record_usage = AsyncMock()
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
                    new=record_usage,
                ),
                patch(
                    "app.repositories.run_repository.RunRepository.create",
                    new=create_mock,
                ),
                patch("app.tasks.eval_tasks.run_evaluation_task.apply_async"),
                patch("uuid.uuid4", return_value="run-usage-ok"),
            ):
                async with _test_app(org_id="org_usage") as (client, session):
                    response = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4o-mini"},
                    )

            assert response.status_code == 202
            record_usage.assert_awaited_once_with("org_usage", api_requests=1, eval_runs=1)
            session.commit.assert_awaited_once()

        _run(_test())
