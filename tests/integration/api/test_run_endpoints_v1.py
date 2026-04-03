"""P3-022 – Integration tests for database-backed run endpoints.

Uses an in-memory SQLite DB and patches the Celery task so no live broker
or database daemon is required.
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401 – register ORM entities
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.run_repository import RunRepository


# ---------------------------------------------------------------------------
# Test DB helpers
# ---------------------------------------------------------------------------


def _make_engine():
    return create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)


@asynccontextmanager
async def _memory_session_factory():
    engine = _make_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# App fixture with DB dependency override
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _test_app(factory):
    """Yield an httpx AsyncClient wired to the FastAPI app with a test DB."""
    from api.main import app
    from api.routers.runs import get_db

    async def _override_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _setup_org(factory) -> tuple[str, str]:
    """Create an org in the test DB; return (org.id, org.name)."""
    async with factory() as session:
        org = await OrganizationRepository(session).create(name="TestCorp")
        await session.commit()
        return org.id, org.name


# ---------------------------------------------------------------------------
# POST /api/v1/runs
# ---------------------------------------------------------------------------


class TestCreateRun:
    def test_returns_202_with_run_id(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                async with _test_app(factory) as client:
                    with patch(
                        "app.tasks.eval_tasks.run_evaluation_task.apply_async"
                    ):
                        resp = await client.post(
                            "/api/v1/runs",
                            json={
                                "model_type": "openai",
                                "model_name": "gpt-4o-mini",
                                "domain": "general",
                                "eval_mode": "fast",
                            },
                            headers={"X-Org-Id": org_id},
                        )
                assert resp.status_code == 202
                body = resp.json()
                assert "run_id" in body
                assert body["status"] == "PENDING"
                assert body["queued"] is True

        _run(_test())

    def test_missing_org_id_header_returns_422(self):
        async def _test():
            async with _memory_session_factory() as factory:
                async with _test_app(factory) as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4"},
                    )
                assert resp.status_code == 422

        _run(_test())

    def test_unknown_org_returns_404(self):
        async def _test():
            async with _memory_session_factory() as factory:
                async with _test_app(factory) as client:
                    resp = await client.post(
                        "/api/v1/runs",
                        json={"model_type": "openai", "model_name": "gpt-4"},
                        headers={"X-Org-Id": str(uuid.uuid4())},
                    )
                assert resp.status_code == 404

        _run(_test())

    def test_run_is_persisted_in_db(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                async with _test_app(factory) as client:
                    with patch(
                        "app.tasks.eval_tasks.run_evaluation_task.apply_async"
                    ):
                        resp = await client.post(
                            "/api/v1/runs",
                            json={
                                "model_type": "groq",
                                "model_name": "llama-3.3-70b",
                                "domain": "medical",
                                "eval_mode": "balanced",
                            },
                            headers={"X-Org-Id": org_id},
                        )
                run_id = resp.json()["run_id"]
                async with factory() as session:
                    run = await RunRepository(session).get_by_run_id(org_id, run_id)
                    assert run is not None
                    assert run.model_name == "llama-3.3-70b"
                    assert run.domain == "medical"

        _run(_test())


# ---------------------------------------------------------------------------
# GET /api/v1/runs/{run_id}
# ---------------------------------------------------------------------------


class TestGetRun:
    def _create_run(self, factory, org_id, run_id):
        async def _inner():
            async with factory() as session:
                await RunRepository(session).create(
                    org_id=org_id, run_id=run_id, model_name="gpt-4o"
                )
                await session.commit()

        asyncio.run(_inner())

    def test_returns_run_status(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                run_id = str(uuid.uuid4())
                async with factory() as session:
                    await RunRepository(session).create(
                        org_id=org_id, run_id=run_id, model_name="gpt-4o"
                    )
                    await session.commit()

                async with _test_app(factory) as client:
                    resp = await client.get(
                        f"/api/v1/runs/{run_id}",
                        headers={"X-Org-Id": org_id},
                    )
                assert resp.status_code == 200
                body = resp.json()
                assert body["run_id"] == run_id
                assert body["status"] == "PENDING"
                assert body["model_name"] == "gpt-4o"

        _run(_test())

    def test_unknown_run_returns_404(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                async with _test_app(factory) as client:
                    resp = await client.get(
                        "/api/v1/runs/nonexistent-run-id",
                        headers={"X-Org-Id": org_id},
                    )
                assert resp.status_code == 404

        _run(_test())

    def test_cross_org_isolation(self):
        """A run is not visible to a different org."""
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                # Create second org
                async with factory() as session:
                    org2 = await OrganizationRepository(session).create(name="OtherCorp")
                    await session.commit()
                    org2_id = org2.id

                run_id = str(uuid.uuid4())
                async with factory() as session:
                    await RunRepository(session).create(
                        org_id=org_id, run_id=run_id, model_name="gpt-4o"
                    )
                    await session.commit()

                async with _test_app(factory) as client:
                    resp = await client.get(
                        f"/api/v1/runs/{run_id}",
                        headers={"X-Org-Id": org2_id},
                    )
                assert resp.status_code == 404  # org2 cannot see org1's run

        _run(_test())


# ---------------------------------------------------------------------------
# GET /api/v1/runs/{run_id}/progress
# ---------------------------------------------------------------------------


class TestGetRunProgress:
    def test_returns_progress_fallback_when_no_redis(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                run_id = str(uuid.uuid4())
                async with factory() as session:
                    await RunRepository(session).create(
                        org_id=org_id, run_id=run_id, model_name="gpt-4o",
                        status="EXECUTING",
                    )
                    await session.commit()

                async with _test_app(factory) as client:
                    resp = await client.get(
                        f"/api/v1/runs/{run_id}/progress",
                        headers={"X-Org-Id": org_id},
                    )
                assert resp.status_code == 200
                body = resp.json()
                assert body["run_id"] == run_id
                assert body["status"] == "EXECUTING"
                assert "percent" in body

        _run(_test())

    def test_complete_run_shows_100_percent_fallback(self):
        async def _test():
            async with _memory_session_factory() as factory:
                org_id, _ = await _setup_org(factory)
                run_id = str(uuid.uuid4())
                async with factory() as session:
                    await RunRepository(session).create(
                        org_id=org_id, run_id=run_id, model_name="gpt-4o",
                        status="COMPLETE",
                    )
                    await session.commit()

                async with _test_app(factory) as client:
                    resp = await client.get(
                        f"/api/v1/runs/{run_id}/progress",
                        headers={"X-Org-Id": org_id},
                    )
                assert resp.status_code == 200
                body = resp.json()
                assert body["percent"] == 100.0

        _run(_test())
