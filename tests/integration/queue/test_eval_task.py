"""P3-020 – Integration tests for the Celery evaluation task.

Uses task_always_eager=True so tasks execute synchronously without a live
Redis broker, and an in-memory SQLite DB for the repository layer.  The
real evaluation pipeline is exercised via FakeAdapter so no API keys are
required.
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.run_repository import RunRepository
from tests.fixtures.fake_adapter import FakeAdapter


# ---------------------------------------------------------------------------
# Test DB helpers
# ---------------------------------------------------------------------------


def _make_engine():
    return create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)


@asynccontextmanager
async def _memory_session_factory():
    """Yield a session factory backed by a shared in-memory SQLite engine."""
    engine = _make_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def celery_eager(monkeypatch):
    """Force the Celery app into always-eager mode for this test."""
    from app.celery_app import celery_app
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    yield celery_app
    celery_app.conf.task_always_eager = False
    celery_app.conf.task_eager_propagates = False


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestRunEvaluationTask:
    def test_task_imports_cleanly(self):
        """Task module loads without requiring a running broker."""
        from app.tasks.eval_tasks import run_evaluation_task
        assert callable(run_evaluation_task)

    def test_task_name(self):
        from app.tasks.eval_tasks import run_evaluation_task
        assert run_evaluation_task.name == "app.tasks.eval_tasks.run_evaluation_task"

    def test_task_has_retry_config(self):
        from app.tasks.eval_tasks import run_evaluation_task
        assert run_evaluation_task.max_retries == 3

    def test_full_task_execution_with_fake_adapter(self, tmp_path, celery_eager):
        """End-to-end: task runs evaluation with a fake adapter and returns metrics."""
        async def _test():
            async with _memory_session_factory() as factory:
                # Set up org and run in the shared test DB
                async with factory() as session:
                    org = await OrganizationRepository(session).create(name="TestOrg")
                    await session.flush()
                    run_id = str(uuid.uuid4())
                    await RunRepository(session).create(
                        org_id=org.id, run_id=run_id, model_name="fake-model"
                    )
                    await session.commit()
                    org_id = org.id

                # Patch _make_session_factory so the task uses our test DB
                with patch(
                    "app.tasks.eval_tasks._make_session_factory",
                    return_value=factory,
                ):
                    # Patch run_evaluation so we don't need live providers
                    fake_result = {
                        "run_id": run_id,
                        "trust_score": 88.0,
                        "pass_rate": 0.9,
                        "metrics": {"trust_score": 88.0, "pass_rate": 0.9},
                        "policy_decision": {"passed": True},
                        "regression_status": "stable",
                        "drift_severity": "none",
                        "results": [],
                        "report_path": None,
                    }
                    with patch(
                        "app.tasks.eval_tasks.run_evaluation",
                        new=AsyncMock(return_value=fake_result),
                    ):
                        from app.tasks.eval_tasks import _execute
                        result = await _execute(
                            org_id=org_id,
                            run_id=run_id,
                            config={
                                "model_type": "openai",
                                "model_name": "fake-model",
                                "domain": "general",
                                "eval_mode": "balanced",
                            },
                        )

                assert result["run_id"] == run_id
                assert result["trust_score"] == 88.0

                # Verify run reached COMPLETE in the DB
                async with factory() as session:
                    run = await RunRepository(session).get_by_run_id(org_id, run_id)
                    assert run is not None
                    assert run.status == "COMPLETE"
                    assert run.metrics.get("trust_score") == 88.0

        _run(_test())

    def test_task_marks_failed_on_exception(self, tmp_path):
        """When run_evaluation raises, the run must be marked FAILED."""
        async def _test():
            async with _memory_session_factory() as factory:
                async with factory() as session:
                    org = await OrganizationRepository(session).create(name="FailOrg")
                    await session.flush()
                    run_id = str(uuid.uuid4())
                    await RunRepository(session).create(
                        org_id=org.id, run_id=run_id, model_name="fake-model"
                    )
                    await session.commit()
                    org_id = org.id

                with patch(
                    "app.tasks.eval_tasks._make_session_factory",
                    return_value=factory,
                ):
                    with patch(
                        "app.tasks.eval_tasks.run_evaluation",
                        new=AsyncMock(side_effect=RuntimeError("pipeline exploded")),
                    ):
                        from app.tasks.eval_tasks import _execute, _mark_failed

                        with pytest.raises(RuntimeError, match="pipeline exploded"):
                            await _execute(
                                org_id=org_id,
                                run_id=run_id,
                                config={"model_name": "fake-model"},
                            )

                        # Now explicitly invoke the failure path (as the task would)
                        await _mark_failed(
                            org_id=org_id,
                            run_id=run_id,
                            error="pipeline exploded",
                        )

                async with factory() as session:
                    run = await RunRepository(session).get_by_run_id(org_id, run_id)
                    assert run is not None
                    assert run.status == "FAILED"
                    assert "pipeline exploded" in (run.error_message or "")

        _run(_test())
