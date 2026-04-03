"""P3-032 – unit tests for Redis-backed token bucket limiting."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.services.rate_limit import TokenBucketRateLimiter
from api.deps import MachineAPIContext, get_api_key_context


def _run(coro):
    return asyncio.run(coro)


class FakeRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    async def get(self, key: str):
        return self.data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None):
        self.data[key] = value
        if ex is not None:
            self.ttls[key] = ex


class TestTokenBucketRateLimiter:
    def test_consume_allows_until_capacity_then_blocks(self):
        async def _test():
            limiter = TokenBucketRateLimiter(redis_client=FakeRedis())
            first = await limiter.consume(api_key_id="key_1", plan="free", now=0.0)
            assert first.allowed is True

            blocked = None
            for _ in range(59):
                await limiter.consume(api_key_id="key_1", plan="free", now=0.0)
            blocked = await limiter.consume(api_key_id="key_1", plan="free", now=0.0)

            assert blocked.allowed is False
            assert blocked.retry_after_seconds is not None
            assert blocked.remaining == 0

        _run(_test())

    def test_consume_refills_after_elapsed_time(self):
        async def _test():
            limiter = TokenBucketRateLimiter(redis_client=FakeRedis())
            for _ in range(60):
                await limiter.consume(api_key_id="key_1", plan="free", now=0.0)

            blocked = await limiter.consume(api_key_id="key_1", plan="free", now=0.0)
            allowed_again = await limiter.consume(api_key_id="key_1", plan="free", now=2.0)

            assert blocked.allowed is False
            assert allowed_again.allowed is True
            assert allowed_again.remaining >= 0

        _run(_test())


class TestAPIKeyRateLimitDependency:
    def test_dependency_returns_machine_context_on_success(self):
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="aiev1.valid.secret",
        )

        async def _test():
            fake_verification = MagicMock(
                key_id="key_1",
                name="Automation",
                scopes=frozenset({"runs:write"}),
            )
            fake_rate_limit = MagicMock(allowed=True)

            with (
                patch(
                    "api.deps.APIKeyService.verify_key",
                    new=AsyncMock(return_value=fake_verification),
                ),
                patch(
                    "api.deps.APIKeyService.record_request",
                    new=AsyncMock(),
                ),
                patch(
                    "api.deps.BillingRepository.get_plan",
                    new=AsyncMock(return_value="pro"),
                ),
                patch(
                    "api.deps.TokenBucketRateLimiter.consume",
                    new=AsyncMock(return_value=fake_rate_limit),
                ),
                patch(
                    "api.deps.UsageMeterService.ensure_within_plan",
                    new=AsyncMock(),
                ),
                patch(
                    "api.deps.UsageMeterService.record_usage",
                    new=AsyncMock(),
                ),
            ):
                result = await get_api_key_context(
                    org_id_hint="org_1",
                    credentials=credentials,
                    session=MagicMock(),
                )

            assert isinstance(result, MachineAPIContext)
            assert result.org_id == "org_1"
            assert result.api_key_id == "key_1"
            assert result.plan == "pro"

        _run(_test())

    def test_dependency_returns_retry_after_on_rate_limit(self):
        credentials = HTTPAuthorizationCredentials(
            scheme="Bearer",
            credentials="aiev1.valid.secret",
        )

        async def _test():
            fake_verification = MagicMock(
                key_id="key_1",
                name="Automation",
                scopes=frozenset({"runs:write"}),
            )
            fake_rate_limit = MagicMock(
                allowed=False,
                retry_after_seconds=3.2,
            )

            with (
                patch(
                    "api.deps.APIKeyService.verify_key",
                    new=AsyncMock(return_value=fake_verification),
                ),
                patch(
                    "api.deps.APIKeyService.record_request",
                    new=AsyncMock(),
                ),
                patch(
                    "api.deps.BillingRepository.get_plan",
                    new=AsyncMock(return_value="free"),
                ),
                patch(
                    "api.deps.TokenBucketRateLimiter.consume",
                    new=AsyncMock(return_value=fake_rate_limit),
                ),
                patch(
                    "api.deps.UsageMeterService.ensure_within_plan",
                    new=AsyncMock(),
                ),
                patch(
                    "api.deps.UsageMeterService.record_usage",
                    new=AsyncMock(),
                ),
            ):
                with pytest.raises(HTTPException) as exc_info:
                    await get_api_key_context(
                        org_id_hint="org_1",
                        credentials=credentials,
                        session=MagicMock(),
                    )

            assert exc_info.value.status_code == 429
            assert exc_info.value.headers == {"Retry-After": "4"}
            assert "Retry in 4s" in exc_info.value.detail

        _run(_test())
