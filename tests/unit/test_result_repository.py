"""P3-014 – Unit tests for suite, result, policy, baseline, and audit repositories."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401
from app.repositories.audit_repository import AuditRepository
from app.repositories.baseline_repository import BaselineRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.policy_repository import PolicyRepository
from app.repositories.result_repository import ResultRepository
from app.repositories.run_repository import RunRepository
from app.repositories.suite_repository import SuiteRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _memory_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


def _run(coro):
    return asyncio.run(coro)


async def _make_org_and_run(session):
    org = await OrganizationRepository(session).create(name="Acme")
    await session.flush()
    run_id = str(uuid.uuid4())
    run = await RunRepository(session).create(
        org_id=org.id, run_id=run_id, model_name="gpt-4"
    )
    await session.flush()
    return org, run


# ---------------------------------------------------------------------------
# SuiteRepository
# ---------------------------------------------------------------------------


class TestSuiteRepository:
    def test_create_and_fetch_suite(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = SuiteRepository(session)
                suite = await repo.create_suite(
                    org_id=org.id,
                    name="My Suite",
                    domain="finance",
                    eval_run_id=run.id,
                )
                await session.commit()
                fetched = await repo.get_suite_by_id(org.id, suite.id)
                assert fetched is not None
                assert fetched.name == "My Suite"

        _run(_test())

    def test_bulk_create_test_cases(self):
        async def _test():
            async with _memory_session() as session:
                org, _ = await _make_org_and_run(session)
                repo = SuiteRepository(session)
                suite = await repo.create_suite(org_id=org.id, name="Suite")
                await session.flush()
                cases = [
                    {"prompt": "What is 2+2?", "category": "math"},
                    {"prompt": "Translate 'hello' to Spanish.", "category": "language"},
                ]
                created = await repo.bulk_create_test_cases(
                    org_id=org.id, suite_id=suite.id, cases=cases
                )
                assert len(created) == 2

                listed = await repo.list_test_cases(org.id, suite.id)
                assert len(listed) == 2

        _run(_test())

    def test_list_suites_pagination(self):
        async def _test():
            async with _memory_session() as session:
                org, _ = await _make_org_and_run(session)
                repo = SuiteRepository(session)
                for i in range(5):
                    await repo.create_suite(org_id=org.id, name=f"Suite {i}")
                await session.commit()
                page = await repo.list_suites(org.id, limit=3, offset=0)
                assert len(page) == 3

        _run(_test())


# ---------------------------------------------------------------------------
# ResultRepository
# ---------------------------------------------------------------------------


class TestResultRepository:
    def test_bulk_create_and_list(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = ResultRepository(session)
                results = [
                    {"prompt": "p1", "score": 0.9, "passed": True, "category": "A"},
                    {"prompt": "p2", "score": 0.4, "passed": False, "category": "B"},
                    {"prompt": "p3", "score": 0.7, "passed": True, "category": "A"},
                ]
                created = await repo.bulk_create(
                    org_id=org.id, eval_run_id=run.id, results=results
                )
                assert len(created) == 3

                all_results = await repo.list_for_run(org.id, run.id)
                assert len(all_results) == 3

        _run(_test())

    def test_filter_by_passed(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = ResultRepository(session)
                results = [
                    {"prompt": "p1", "passed": True},
                    {"prompt": "p2", "passed": False},
                ]
                await repo.bulk_create(org_id=org.id, eval_run_id=run.id, results=results)
                await session.commit()

                passed = await repo.list_for_run(org.id, run.id, passed=True)
                failed = await repo.list_for_run(org.id, run.id, passed=False)
                assert len(passed) == 1
                assert len(failed) == 1

        _run(_test())

    def test_org_isolation(self):
        async def _test():
            async with _memory_session() as session:
                org_a = await OrganizationRepository(session).create(name="A")
                org_b = await OrganizationRepository(session).create(name="B")
                await session.flush()
                run_a = await RunRepository(session).create(
                    org_id=org_a.id, run_id=str(uuid.uuid4()), model_name="m"
                )
                await session.flush()
                repo = ResultRepository(session)
                await repo.bulk_create(
                    org_id=org_a.id, eval_run_id=run_a.id, results=[{"prompt": "p"}]
                )
                await session.commit()
                # Org B querying with org_a's run_id should see nothing
                results = await repo.list_for_run(org_b.id, run_a.id)
                assert results == []

        _run(_test())


# ---------------------------------------------------------------------------
# PolicyRepository
# ---------------------------------------------------------------------------


class TestPolicyRepository:
    def test_create_and_fetch(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = PolicyRepository(session)
                decision = await repo.create(
                    org_id=org.id,
                    eval_run_id=run.id,
                    run_id=run.run_id,
                    model_name="gpt-4",
                    passed=True,
                    gate_results={"trust_gate": "pass"},
                    metrics={"trust_score": 88.0},
                )
                await session.commit()
                fetched = await repo.get_by_run_id(org.id, run.id)
                assert fetched is not None
                assert fetched.passed is True

        _run(_test())

    def test_list_filter_by_passed(self):
        async def _test():
            async with _memory_session() as session:
                org_a = await OrganizationRepository(session).create(name="A")
                org_b = await OrganizationRepository(session).create(name="B")
                await session.flush()
                run_ids = [str(uuid.uuid4()) for _ in range(3)]
                runs = []
                for rid in run_ids:
                    r = await RunRepository(session).create(
                        org_id=org_a.id, run_id=rid, model_name="m"
                    )
                    runs.append(r)
                await session.flush()
                repo = PolicyRepository(session)
                for i, r in enumerate(runs):
                    await repo.create(
                        org_id=org_a.id,
                        eval_run_id=r.id,
                        run_id=r.run_id,
                        model_name="m",
                        passed=(i % 2 == 0),
                    )
                await session.commit()
                passed = await repo.list_for_org(org_a.id, passed=True)
                failed = await repo.list_for_org(org_a.id, passed=False)
                assert len(passed) == 2
                assert len(failed) == 1

        _run(_test())


# ---------------------------------------------------------------------------
# BaselineRepository
# ---------------------------------------------------------------------------


class TestBaselineRepository:
    def test_create_and_fetch(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = BaselineRepository(session)
                baseline = await repo.create(
                    org_id=org.id,
                    run_id=run.run_id,
                    model_name="gpt-4",
                    metrics={"trust_score": 80.0},
                    set_by="admin",
                )
                await session.commit()
                listed = await repo.list_for_org(org.id)
                assert len(listed) == 1
                assert listed[0].metrics["trust_score"] == 80.0

        _run(_test())

    def test_update_metrics(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = BaselineRepository(session)
                b = await repo.create(
                    org_id=org.id,
                    run_id=run.run_id,
                    model_name="gpt-4",
                    metrics={"trust_score": 75.0},
                )
                await session.flush()
                updated = await repo.update_metrics(
                    org.id, b.id, metrics={"trust_score": 85.0}, reason="re-evaluated"
                )
                assert updated is not None
                assert updated.metrics["trust_score"] == 85.0

        _run(_test())


# ---------------------------------------------------------------------------
# AuditRepository
# ---------------------------------------------------------------------------


class TestAuditRepository:
    def test_log_and_list(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = AuditRepository(session)
                await repo.log(
                    org_id=org.id,
                    actor_id="user_abc",
                    action="run.created",
                    target_type="eval_run",
                    target_id=run.id,
                    eval_run_id=run.id,
                )
                await session.commit()
                logs = await repo.list_for_org(org.id)
                assert len(logs) == 1
                assert logs[0].action == "run.created"

        _run(_test())

    def test_filter_by_action(self):
        async def _test():
            async with _memory_session() as session:
                org, run = await _make_org_and_run(session)
                repo = AuditRepository(session)
                await repo.log(
                    org_id=org.id, actor_id="u", action="run.created",
                    target_type="eval_run", target_id=run.id,
                )
                await repo.log(
                    org_id=org.id, actor_id="u", action="run.completed",
                    target_type="eval_run", target_id=run.id,
                )
                await session.commit()
                created = await repo.list_for_org(org.id, action="run.created")
                assert len(created) == 1

        _run(_test())
