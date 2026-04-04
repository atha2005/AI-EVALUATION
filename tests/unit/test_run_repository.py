"""P3-013 – Unit tests for OrganizationRepository, ModelRepository, RunRepository.

Uses an in-memory SQLite database (aiosqlite) so no external services are
required.  Each test creates its own isolated database.
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401 – register ORM metadata
from app.repositories.model_repository import ModelRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.run_repository import RunRepository


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _memory_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async session backed by an in-memory SQLite database."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


def _run(coro):
    """Execute a coroutine in a new event loop (test helper)."""
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# OrganizationRepository
# ---------------------------------------------------------------------------


class TestOrganizationRepository:
    def test_create_and_get_by_id(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                org = await repo.create(name="Acme", external_org_id="clerk_abc", slug="acme")
                await session.commit()
                fetched = await repo.get_by_id(org.id)
                assert fetched is not None
                assert fetched.name == "Acme"

        _run(_test())

    def test_get_by_external_id(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                org = await repo.create(name="Acme", external_org_id="clerk_xyz")
                await session.commit()
                fetched = await repo.get_by_external_id("clerk_xyz")
                assert fetched is not None
                assert fetched.id == org.id

        _run(_test())

    def test_get_by_slug(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                await repo.create(name="Acme", slug="acme-co")
                await session.commit()
                fetched = await repo.get_by_slug("acme-co")
                assert fetched is not None

        _run(_test())

    def test_get_by_id_returns_none_for_unknown(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                result = await repo.get_by_id(str(uuid.uuid4()))
                assert result is None

        _run(_test())

    def test_update_name(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                org = await repo.create(name="Old Name")
                await session.commit()
                updated = await repo.update(org.id, name="New Name")
                assert updated is not None
                assert updated.name == "New Name"

        _run(_test())

    def test_list_all(self):
        async def _test():
            async with _memory_session() as session:
                repo = OrganizationRepository(session)
                await repo.create(name="A")
                await repo.create(name="B")
                await session.commit()
                orgs = await repo.list_all()
                assert len(orgs) == 2

        _run(_test())


# ---------------------------------------------------------------------------
# ModelRepository
# ---------------------------------------------------------------------------


class TestModelRepository:
    def test_create_and_fetch(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                model_repo = ModelRepository(session)
                model = await model_repo.create(
                    org_id=org.id,
                    model_id="gpt-4",
                    model_name="GPT-4",
                    provider="openai",
                )
                await session.commit()

                fetched = await model_repo.get_by_model_id(org.id, "gpt-4")
                assert fetched is not None
                assert fetched.model_name == "GPT-4"

        _run(_test())

    def test_org_isolation(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org_a = await org_repo.create(name="A")
                org_b = await org_repo.create(name="B")
                await session.flush()

                model_repo = ModelRepository(session)
                await model_repo.create(
                    org_id=org_a.id, model_id="gpt-4-a", model_name="GPT-4", provider="openai"
                )
                await session.commit()

                # Org B should not see org A's model
                result = await model_repo.get_by_model_id(org_b.id, "gpt-4-a")
                assert result is None

        _run(_test())

    def test_list_for_org_active_only(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                model_repo = ModelRepository(session)
                m1 = await model_repo.create(
                    org_id=org.id, model_id="m1", model_name="M1", provider="openai"
                )
                await session.flush()
                await model_repo.update(org.id, m1.id, is_active=False)
                await model_repo.create(
                    org_id=org.id, model_id="m2", model_name="M2", provider="openai"
                )
                await session.commit()

                active = await model_repo.list_for_org(org.id, active_only=True)
                all_models = await model_repo.list_for_org(org.id)
                assert len(active) == 1
                assert len(all_models) == 2

        _run(_test())


# ---------------------------------------------------------------------------
# RunRepository
# ---------------------------------------------------------------------------


class TestRunRepository:
    def test_create_and_fetch_by_run_id(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                run_repo = RunRepository(session)
                run_id = str(uuid.uuid4())
                run = await run_repo.create(
                    org_id=org.id,
                    run_id=run_id,
                    model_name="gpt-4",
                )
                await session.commit()

                fetched = await run_repo.get_by_run_id(org.id, run_id)
                assert fetched is not None
                assert fetched.run_id == run_id
                assert fetched.status == "PENDING"

        _run(_test())

    def test_update_status(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                run_repo = RunRepository(session)
                run_id = str(uuid.uuid4())
                await run_repo.create(org_id=org.id, run_id=run_id, model_name="gpt-4")
                await session.flush()

                updated = await run_repo.update_status(org.id, run_id, status="EXECUTING")
                assert updated is not None
                assert updated.status == "EXECUTING"

        _run(_test())

    def test_complete_persists_metrics(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                run_repo = RunRepository(session)
                run_id = str(uuid.uuid4())
                await run_repo.create(org_id=org.id, run_id=run_id, model_name="gpt-4")
                await session.flush()

                metrics = {"trust_score": 87.5, "pass_rate": 0.9}
                completed = await run_repo.complete(org.id, run_id, metrics=metrics)
                assert completed is not None
                assert completed.status == "COMPLETE"
                assert completed.metrics["trust_score"] == 87.5
                assert completed.completed_at is not None

        _run(_test())

    def test_org_isolation(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org_a = await org_repo.create(name="A")
                org_b = await org_repo.create(name="B")
                await session.flush()

                run_repo = RunRepository(session)
                run_id = str(uuid.uuid4())
                await run_repo.create(org_id=org_a.id, run_id=run_id, model_name="gpt-4")
                await session.commit()

                # Org B should not see org A's run
                result = await run_repo.get_by_run_id(org_b.id, run_id)
                assert result is None

        _run(_test())

    def test_list_for_org_pagination(self):
        async def _test():
            async with _memory_session() as session:
                org_repo = OrganizationRepository(session)
                org = await org_repo.create(name="Acme")
                await session.flush()

                run_repo = RunRepository(session)
                for _ in range(5):
                    await run_repo.create(
                        org_id=org.id, run_id=str(uuid.uuid4()), model_name="gpt-4"
                    )
                await session.commit()

                page1 = await run_repo.list_for_org(org.id, limit=3, offset=0)
                page2 = await run_repo.list_for_org(org.id, limit=3, offset=3)
                assert len(page1) == 3
                assert len(page2) == 2

        _run(_test())
