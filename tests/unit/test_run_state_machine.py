"""P3-019 – Unit tests for the run state machine."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.run_repository import RunRepository
from app.services.run_state import (
    ALLOWED_TRANSITIONS,
    ALL_STATES,
    InvalidTransitionError,
    RunNotFoundError,
    RunStateMachine,
    TERMINAL_STATES,
)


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


async def _make_run(session, *, status: str = "PENDING") -> tuple[str, str]:
    org = await OrganizationRepository(session).create(name="Acme")
    await session.flush()
    run_id = str(uuid.uuid4())
    await RunRepository(session).create(
        org_id=org.id, run_id=run_id, model_name="gpt-4", status=status
    )
    await session.flush()
    return org.id, run_id


# ---------------------------------------------------------------------------
# Static rules
# ---------------------------------------------------------------------------


class TestStateDefinitions:
    def test_terminal_states(self):
        assert TERMINAL_STATES == {"COMPLETE", "FAILED"}

    def test_all_states_contains_expected(self):
        expected = {
            "PENDING", "QUEUED", "GENERATING_TESTS", "EXECUTING",
            "EVALUATING", "AGGREGATING", "COMPLETE", "FAILED",
        }
        assert expected == ALL_STATES

    def test_terminal_states_have_no_outgoing(self):
        for s in TERMINAL_STATES:
            assert ALLOWED_TRANSITIONS[s] == frozenset()


# ---------------------------------------------------------------------------
# Happy-path transitions
# ---------------------------------------------------------------------------


class TestValidTransitions:
    def test_pending_to_queued(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session)
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                run = await machine.transition("QUEUED")
                assert run.status == "QUEUED"
        _run(_test())

    def test_full_happy_path(self):
        """PENDING → QUEUED → EXECUTING → EVALUATING → AGGREGATING → COMPLETE."""
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session)
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                for state in ("QUEUED", "EXECUTING", "EVALUATING", "AGGREGATING", "COMPLETE"):
                    run = await machine.transition(state)
                    assert run.status == state
                assert run.completed_at is not None
        _run(_test())

    def test_generating_tests_path(self):
        """PENDING → QUEUED → GENERATING_TESTS → EXECUTING."""
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session)
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                for state in ("QUEUED", "GENERATING_TESTS", "EXECUTING"):
                    run = await machine.transition(state)
                    assert run.status == state
        _run(_test())

    def test_any_state_can_fail(self):
        for from_state in ("PENDING", "QUEUED", "GENERATING_TESTS", "EXECUTING",
                           "EVALUATING", "AGGREGATING"):
            async def _test(fs=from_state):
                async with _memory_session() as session:
                    org_id, run_id = await _make_run(session, status=fs)
                    machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                    run = await machine.fail(error_message="boom")
                    assert run.status == "FAILED"
                    assert run.error_message == "boom"
            _run(_test())

    def test_complete_sets_completed_at(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session, status="AGGREGATING")
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                run = await machine.transition("COMPLETE")
                assert run.completed_at is not None
        _run(_test())


# ---------------------------------------------------------------------------
# Invalid transitions
# ---------------------------------------------------------------------------


class TestInvalidTransitions:
    def test_cannot_go_backwards(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session, status="EXECUTING")
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                with pytest.raises(InvalidTransitionError):
                    await machine.transition("PENDING")
        _run(_test())

    def test_cannot_skip_states(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session)
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                # PENDING → COMPLETE is not allowed directly
                with pytest.raises(InvalidTransitionError):
                    await machine.transition("COMPLETE")
        _run(_test())

    def test_terminal_state_is_stuck(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session, status="COMPLETE")
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                with pytest.raises(InvalidTransitionError):
                    await machine.transition("QUEUED")
        _run(_test())

    def test_unknown_target_raises(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session)
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                with pytest.raises(InvalidTransitionError):
                    await machine.transition("BOGUS_STATE")
        _run(_test())

    def test_run_not_found_raises(self):
        async def _test():
            async with _memory_session() as session:
                org = await OrganizationRepository(session).create(name="Acme")
                await session.flush()
                machine = RunStateMachine(
                    session, org_id=org.id, run_id="nonexistent-run-id"
                )
                with pytest.raises(RunNotFoundError):
                    await machine.transition("QUEUED")
        _run(_test())


# ---------------------------------------------------------------------------
# current_state
# ---------------------------------------------------------------------------


class TestCurrentState:
    def test_returns_current_status(self):
        async def _test():
            async with _memory_session() as session:
                org_id, run_id = await _make_run(session, status="EXECUTING")
                machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
                assert await machine.current_state() == "EXECUTING"
        _run(_test())

    def test_not_found_raises(self):
        async def _test():
            async with _memory_session() as session:
                org = await OrganizationRepository(session).create(name="X")
                await session.flush()
                machine = RunStateMachine(session, org_id=org.id, run_id="ghost")
                with pytest.raises(RunNotFoundError):
                    await machine.current_state()
        _run(_test())
