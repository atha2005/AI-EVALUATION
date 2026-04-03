"""P3-033 – unit tests for plan-aware usage metering."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.usage_meter import (
    PlanLimitExceededError,
    UsageMeterService,
    current_billing_period,
)


def _run(coro):
    return asyncio.run(coro)


class TestUsageMeterService:
    def test_current_billing_period_uses_utc_month(self):
        assert current_billing_period().count("-") == 1

    def test_record_usage_delegates_all_supported_counters(self):
        async def _test():
            usage_repo = MagicMock()
            usage_repo.increment = AsyncMock(return_value=SimpleNamespace())
            billing_repo = MagicMock()
            service = UsageMeterService(usage_repo, billing_repo)

            await service.record_usage(
                "org_1",
                eval_runs=1,
                test_cases_executed=12,
                judge_calls=5,
                storage_bytes=2048,
                api_requests=2,
                llm_tokens_consumed=300,
            )

            kwargs = usage_repo.increment.await_args.kwargs
            assert kwargs["eval_runs"] == 1
            assert kwargs["test_cases_executed"] == 12
            assert kwargs["judge_calls"] == 5
            assert kwargs["storage_bytes"] == 2048
            assert kwargs["api_requests"] == 2
            assert kwargs["llm_tokens_consumed"] == 300

        _run(_test())

    def test_ensure_within_plan_allows_usage_below_default_free_limit(self):
        async def _test():
            usage_repo = MagicMock()
            usage_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(eval_runs=1, api_requests=99)
            )
            billing_repo = MagicMock()
            billing_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(plan="free", plan_limits={})
            )
            service = UsageMeterService(usage_repo, billing_repo)

            await service.ensure_within_plan("org_1", eval_runs=1, api_requests=1)

        _run(_test())

    def test_ensure_within_plan_raises_when_limit_exceeded(self):
        async def _test():
            usage_repo = MagicMock()
            usage_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(eval_runs=10, api_requests=0)
            )
            billing_repo = MagicMock()
            billing_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(plan="free", plan_limits={})
            )
            service = UsageMeterService(usage_repo, billing_repo)

            with pytest.raises(PlanLimitExceededError) as exc_info:
                await service.ensure_within_plan("org_1", eval_runs=1)

            assert exc_info.value.metric == "eval_runs"
            assert exc_info.value.limit == 10

        _run(_test())

    def test_plan_limit_overrides_replace_default_values(self):
        async def _test():
            usage_repo = MagicMock()
            usage_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(api_requests=3)
            )
            billing_repo = MagicMock()
            billing_repo.get_or_create = AsyncMock(
                return_value=SimpleNamespace(
                    plan="free",
                    plan_limits={"api_requests": 3},
                )
            )
            service = UsageMeterService(usage_repo, billing_repo)

            with pytest.raises(PlanLimitExceededError):
                await service.ensure_within_plan("org_1", api_requests=1)

        _run(_test())
