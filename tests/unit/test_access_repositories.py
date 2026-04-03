"""P3-015 – Unit tests for membership, API key, usage, and billing repositories."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401
from app.repositories.api_key_repository import APIKeyRepository
from app.repositories.billing_repository import BillingRepository
from app.repositories.membership_repository import MembershipRepository
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.usage_repository import UsageRepository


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


async def _make_org(session):
    org = await OrganizationRepository(session).create(name="Acme")
    await session.flush()
    return org


# ---------------------------------------------------------------------------
# MembershipRepository
# ---------------------------------------------------------------------------


class TestMembershipRepository:
    def test_add_and_get_member(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = MembershipRepository(session)
                member = await repo.add_member(org_id=org.id, user_id="user_1", role="admin")
                await session.commit()
                fetched = await repo.get_member(org.id, "user_1")
                assert fetched is not None
                assert fetched.role == "admin"

        _run(_test())

    def test_get_role_returns_none_for_non_member(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = MembershipRepository(session)
                role = await repo.get_role(org.id, "unknown_user")
                assert role is None

        _run(_test())

    def test_deactivate_member(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = MembershipRepository(session)
                await repo.add_member(org_id=org.id, user_id="user_1")
                await session.flush()
                await repo.deactivate(org.id, "user_1")
                active = await repo.list_members(org.id, active_only=True)
                assert len(active) == 0

        _run(_test())

    def test_update_role(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = MembershipRepository(session)
                await repo.add_member(org_id=org.id, user_id="user_1", role="member")
                await session.flush()
                updated = await repo.update_role(org.id, "user_1", role="admin")
                assert updated is not None
                assert updated.role == "admin"

        _run(_test())

    def test_scope_isolation(self):
        async def _test():
            async with _memory_session() as session:
                org_a = await OrganizationRepository(session).create(name="A")
                org_b = await OrganizationRepository(session).create(name="B")
                await session.flush()
                repo = MembershipRepository(session)
                await repo.add_member(org_id=org_a.id, user_id="user_1")
                await session.commit()
                # Org B should not see org A's members
                result = await repo.get_member(org_b.id, "user_1")
                assert result is None

        _run(_test())


# ---------------------------------------------------------------------------
# APIKeyRepository
# ---------------------------------------------------------------------------


class TestAPIKeyRepository:
    def test_create_and_list(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = APIKeyRepository(session)
                key = await repo.create(
                    org_id=org.id,
                    name="CI Key",
                    key_prefix="aiev1",
                    key_hash="bcrypt$hash$here",
                    scopes={"runs": "write"},
                )
                await session.commit()
                keys = await repo.list_for_org(org.id)
                assert len(keys) == 1
                assert keys[0].name == "CI Key"

        _run(_test())

    def test_no_raw_secret_returned(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = APIKeyRepository(session)
                key = await repo.create(
                    org_id=org.id,
                    name="Key",
                    key_prefix="pfx",
                    key_hash="hash",
                )
                await session.commit()
                fetched = await repo.get_by_id(org.id, key.id)
                assert fetched is not None
                # Verify no raw secret attribute exists
                assert not hasattr(fetched, "raw_secret")
                assert not hasattr(fetched, "secret")

        _run(_test())

    def test_revoke(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = APIKeyRepository(session)
                key = await repo.create(
                    org_id=org.id, name="K", key_prefix="p", key_hash="h"
                )
                await session.flush()
                await repo.revoke(org.id, key.id)
                active = await repo.list_for_org(org.id, active_only=True)
                assert len(active) == 0

        _run(_test())

    def test_find_by_prefix(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = APIKeyRepository(session)
                await repo.create(org_id=org.id, name="K1", key_prefix="abc", key_hash="h1")
                await repo.create(org_id=org.id, name="K2", key_prefix="xyz", key_hash="h2")
                await session.commit()
                found = await repo.find_by_prefix(org.id, "abc")
                assert len(found) == 1

        _run(_test())


# ---------------------------------------------------------------------------
# UsageRepository
# ---------------------------------------------------------------------------


class TestUsageRepository:
    def test_get_or_create(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = UsageRepository(session)
                record = await repo.get_or_create(org.id, "2026-04")
                await session.commit()
                assert record.eval_runs == 0

        _run(_test())

    def test_increment_counters(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = UsageRepository(session)
                await repo.increment(
                    org.id, "2026-04",
                    eval_runs=1,
                    test_cases_executed=10,
                    judge_calls=4,
                    storage_bytes=2048,
                    api_requests=5,
                    llm_tokens_consumed=123,
                )
                await session.flush()
                record = await repo.get_or_create(org.id, "2026-04")
                assert record.eval_runs == 1
                assert record.test_cases_executed == 10
                assert record.judge_calls == 4
                assert record.storage_bytes == 2048
                assert record.api_requests == 5
                assert record.llm_tokens_consumed == 123

        _run(_test())

    def test_idempotent_get_or_create(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = UsageRepository(session)
                r1 = await repo.get_or_create(org.id, "2026-04")
                r2 = await repo.get_or_create(org.id, "2026-04")
                assert r1.id == r2.id

        _run(_test())


# ---------------------------------------------------------------------------
# BillingRepository
# ---------------------------------------------------------------------------


class TestBillingRepository:
    def test_get_or_create_defaults_to_free(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = BillingRepository(session)
                sub = await repo.get_or_create(org.id)
                assert sub.plan == "free"
                assert sub.status == "active"

        _run(_test())

    def test_update_plan(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = BillingRepository(session)
                sub = await repo.update_plan(
                    org.id,
                    plan="pro",
                    provider="stripe",
                    external_subscription_id="sub_abc",
                )
                assert sub.plan == "pro"
                assert sub.provider == "stripe"

        _run(_test())

    def test_cancel(self):
        async def _test():
            async with _memory_session() as session:
                org = await _make_org(session)
                repo = BillingRepository(session)
                await repo.update_plan(org.id, plan="pro")
                await session.flush()
                cancelled = await repo.cancel(org.id)
                assert cancelled.status == "cancelled"

        _run(_test())
