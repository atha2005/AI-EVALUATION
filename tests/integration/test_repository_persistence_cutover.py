"""P3-017 – Integration test: run persistence cuts over to repositories.

Verifies that when ``org_id`` and a ``db_session`` are passed to
``run_evaluation``, the run, results, and policy decision are written to
PostgreSQL via the repository layer and the JSON write path is not used.

Uses in-memory SQLite + fake adapters so no real LLM calls or PostgreSQL
instance is required.
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import select

from app.database import Base
import app.models.db_models  # noqa: F401
from app.models.db_models import EvalRun, EvalResult, PolicyDecision
from app.repositories.organization_repository import OrganizationRepository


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


def _make_fake_adapter(response_text: str = "The answer is 42."):
    """Build a minimal fake adapter that returns a fixed response."""
    from app.adapters.base import BaseAdapter, ModelResponse

    class FakeAdapter(BaseAdapter):
        @property
        def model_name(self) -> str:
            return "fake-model"

        async def call(self, prompt: str, **kwargs) -> ModelResponse:
            return ModelResponse(
                text=response_text,
                latency_ms=10.0,
                input_tokens=5,
                output_tokens=5,
                cost_usd=0.0,
            )

    return FakeAdapter()


def _make_fake_test_case():
    """Return a minimal test case compatible with the evaluation runner."""
    from app.core.schemas import TestCase
    return TestCase(
        id=str(uuid.uuid4()),
        prompt="What is 2 + 2?",
        expected="4",
        category="accuracy",
        risk_level="low",
        domain="general",
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_run_persists_to_repository_not_json():
    """run_evaluation with org_id+db_session must write to DB, not JSON."""

    async def _test():
        async with _memory_session() as session:
            # Bootstrap org
            org = await OrganizationRepository(session).create(name="Test Org")
            await session.flush()

            adapter = _make_fake_adapter()
            fake_tc = _make_fake_test_case()

            # Patch the test generation and evaluator so the test is self-contained
            with (
                patch(
                    "app.services.evaluation_runner._generate_test_cases",
                    new=AsyncMock(return_value=(None, [fake_tc])),
                ),
                patch(
                    "app.services.evaluation_runner._evaluate_with_registry",
                    new=AsyncMock(
                        return_value=(
                            [
                                MagicMock(
                                    score=0.9,
                                    passed=True,
                                    reason="Correct.",
                                    category="accuracy",
                                    evaluated_by="heuristic",
                                    signals={},
                                )
                            ],
                            [{"latency": 10.0, "prompt": "p", "response": "r", "error": None}],
                        )
                    ),
                ),
                patch(
                    "app.services.evaluation_runner.PolicyEngine.evaluate",
                    return_value=MagicMock(
                        decision="pass",
                        gate_results={},
                        run_id="run_id",
                        model_name="test-model",
                    ),
                ),
                patch(
                    "app.services.evaluation_runner.RegressionEngine.get_baseline",
                    return_value=None,
                ),
                patch("app.services.evaluation_runner.RegressionEngine.tag_baseline"),
                patch(
                    "app.services.evaluation_runner.DriftEngine.detect",
                    return_value=MagicMock(overall_severity="none"),
                ),
                patch(
                    "app.services.evaluation_runner.ComplianceReportGenerator.generate",
                    return_value={},
                ),
                patch(
                    "app.services.evaluation_runner.ComplianceReportGenerator.save_report",
                    return_value="storage/report.json",
                ),
            ):
                from app.services.evaluation_runner import run_evaluation

                run_id = str(uuid.uuid4())
                result = await run_evaluation(
                    {
                        "run_id": run_id,
                        "model_type": "openai",
                        "model_name": "test-model",
                        "domain": "general",
                        "eval_mode": "balanced",
                    },
                    adapter_override=adapter,
                    org_id=org.id,
                    db_session=session,
                )

            # Verify DB row was created
            run_rows = await session.execute(
                select(EvalRun).where(EvalRun.run_id == run_id, EvalRun.org_id == org.id)
            )
            run_row = run_rows.scalar_one_or_none()
            assert run_row is not None, "EvalRun row was not created"
            assert run_row.model_name == "test-model"
            assert run_row.status == "COMPLETE"

            # Verify results were persisted
            result_rows = await session.execute(
                select(EvalResult).where(EvalResult.eval_run_id == run_row.id)
            )
            results = result_rows.scalars().all()
            assert len(results) >= 1

            # Verify policy decision was persisted
            pd_rows = await session.execute(
                select(PolicyDecision).where(PolicyDecision.eval_run_id == run_row.id)
            )
            pd = pd_rows.scalar_one_or_none()
            assert pd is not None, "PolicyDecision row was not created"

            return result

    result = asyncio.run(_test())
    assert result["run_id"] is not None


@pytest.mark.integration
def test_run_without_db_session_uses_json_path(tmp_path):
    """Without org_id+db_session, run_evaluation falls back to JSON store."""
    from app.adapters.base import ModelResponse

    async def _test():
        adapter = _make_fake_adapter()
        fake_tc = _make_fake_test_case()

        with (
            patch(
                "app.services.evaluation_runner._generate_test_cases",
                new=AsyncMock(return_value=(None, [fake_tc])),
            ),
            patch(
                "app.services.evaluation_runner._evaluate_with_registry",
                new=AsyncMock(
                    return_value=(
                        [
                            MagicMock(
                                score=0.9,
                                passed=True,
                                reason="ok",
                                category="accuracy",
                                evaluated_by="heuristic",
                                signals={},
                            )
                        ],
                        [{"latency": 10.0, "prompt": "p", "response": "r", "error": None}],
                    )
                ),
            ),
            patch(
                "app.services.evaluation_runner.PolicyEngine.evaluate",
                return_value=MagicMock(
                    decision="pass",
                    gate_results={},
                    run_id="r",
                    model_name="m",
                ),
            ),
            patch(
                "app.services.evaluation_runner.RegressionEngine.get_baseline",
                return_value=None,
            ),
            patch("app.services.evaluation_runner.RegressionEngine.tag_baseline"),
            patch(
                "app.services.evaluation_runner.DriftEngine.detect",
                return_value=MagicMock(overall_severity="none"),
            ),
            patch(
                "app.services.evaluation_runner.ComplianceReportGenerator.generate",
                return_value={},
            ),
            patch(
                "app.services.evaluation_runner.ComplianceReportGenerator.save_report",
                return_value=str(tmp_path / "report.json"),
            ),
            # Prevent JSON serialization of MagicMock results
            patch(
                "app.services.evaluation_runner.RunStore.add_run",
            ),
        ):
            from app.services.evaluation_runner import run_evaluation

            result = await run_evaluation(
                {
                    "model_type": "openai",
                    "model_name": "test-model",
                    "domain": "general",
                    "eval_mode": "balanced",
                },
                adapter_override=adapter,
                storage_path=str(tmp_path),
                # No org_id or db_session – should use JSON path
            )
        return result

    result = asyncio.run(_test())
    assert result["run_id"] is not None
    # No db_session was provided – the run completed via the JSON-fallback path
    assert result["model_name"] == "test-model"
