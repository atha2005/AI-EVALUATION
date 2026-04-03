"""Redis-backed token bucket rate limiting for machine-access API flows."""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass

from app.core.settings import get_settings


@dataclass(frozen=True, slots=True)
class BucketConfig:
    capacity: int
    refill_rate_per_second: float


@dataclass(frozen=True, slots=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: float | None
    reset_after_seconds: float


PLAN_BUCKETS: dict[str, BucketConfig] = {
    "free": BucketConfig(capacity=60, refill_rate_per_second=1.0),
    "pro": BucketConfig(capacity=300, refill_rate_per_second=5.0),
    "enterprise": BucketConfig(capacity=1200, refill_rate_per_second=20.0),
}


def _bucket_key(*, api_key_id: str, plan: str) -> str:
    return f"phase3:ratelimit:{plan}:{api_key_id}"


class TokenBucketRateLimiter:
    """Token bucket limiter backed by Redis GET/SET state."""

    def __init__(self, redis_client=None) -> None:
        self._redis_client = redis_client

    async def _get_client(self):
        if self._redis_client is not None:
            return self._redis_client
        settings = get_settings()
        if not settings.redis.enabled or not settings.redis.url:
            return None
        import redis.asyncio as aioredis  # type: ignore[import-untyped]

        return aioredis.from_url(
            settings.redis.url,
            encoding="utf-8",
            decode_responses=True,
        )

    async def consume(
        self,
        *,
        api_key_id: str,
        plan: str,
        now: float | None = None,
    ) -> RateLimitResult:
        bucket = PLAN_BUCKETS.get(plan, PLAN_BUCKETS["free"])
        current_time = now if now is not None else time.time()
        redis_client = await self._get_client()
        if redis_client is None:
            return RateLimitResult(
                allowed=True,
                limit=bucket.capacity,
                remaining=bucket.capacity - 1,
                retry_after_seconds=None,
                reset_after_seconds=0.0,
            )

        cache_key = _bucket_key(api_key_id=api_key_id, plan=plan)
        raw_state = await redis_client.get(cache_key)
        if raw_state:
            state = json.loads(raw_state)
            tokens = float(state.get("tokens", bucket.capacity))
            last_refill = float(state.get("last_refill", current_time))
        else:
            tokens = float(bucket.capacity)
            last_refill = current_time

        elapsed = max(0.0, current_time - last_refill)
        tokens = min(
            float(bucket.capacity),
            tokens + (elapsed * bucket.refill_rate_per_second),
        )

        if tokens >= 1.0:
            tokens -= 1.0
            allowed = True
            retry_after_seconds = None
        else:
            allowed = False
            retry_after_seconds = (1.0 - tokens) / bucket.refill_rate_per_second

        ttl_seconds = max(1, math.ceil(bucket.capacity / bucket.refill_rate_per_second))
        state = {
            "tokens": tokens,
            "last_refill": current_time,
        }
        await redis_client.set(cache_key, json.dumps(state), ex=ttl_seconds)

        remaining = max(0, math.floor(tokens))
        reset_after_seconds = (
            (bucket.capacity - tokens) / bucket.refill_rate_per_second
            if tokens < bucket.capacity
            else 0.0
        )
        return RateLimitResult(
            allowed=allowed,
            limit=bucket.capacity,
            remaining=remaining,
            retry_after_seconds=retry_after_seconds,
            reset_after_seconds=reset_after_seconds,
        )


__all__ = [
    "BucketConfig",
    "PLAN_BUCKETS",
    "RateLimitResult",
    "TokenBucketRateLimiter",
]
