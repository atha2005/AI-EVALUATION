"""P3-021: Redis progress publisher.

Publishes per-run progress payloads to a Redis pub/sub channel so that the
API, WebSocket stream, and dashboard can display live evaluation progress
without polling the database.

Design rules:
- Redis is optional. When not configured, all publish calls are no-ops.
- Channel name: ``{settings.redis.progress_channel}:{run_id}``
  Default base channel: ``phase3:progress``
- Every published message is a JSON object with a fixed schema.
- ETA is estimated from the rolling average time per completed item.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Payload helpers
# ---------------------------------------------------------------------------


def build_payload(
    *,
    run_id: str,
    status: str,
    completed: int,
    total: int,
    latest_result_summary: str | None = None,
    started_at: float | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a progress payload dict.

    Parameters
    ----------
    run_id:
        Pipeline run identifier.
    status:
        Current state machine status (e.g. ``EXECUTING``).
    completed:
        Number of test-cases completed so far.
    total:
        Total test-cases in the evaluation batch.
    latest_result_summary:
        Optional human-readable summary of the most recently scored result.
    started_at:
        Unix timestamp when the evaluation started (used for ETA).
    extra:
        Arbitrary additional keys to merge into the payload.

    Returns
    -------
    dict that can be JSON-serialised and published to Redis.
    """
    percent = round((completed / total * 100), 1) if total > 0 else 0.0
    eta_seconds = _estimate_eta(completed=completed, total=total, started_at=started_at)

    payload: dict[str, Any] = {
        "run_id": run_id,
        "status": status,
        "completed": completed,
        "total": total,
        "percent": percent,
        "eta_seconds": eta_seconds,
        "latest_result_summary": latest_result_summary,
        "ts": time.time(),
    }
    if extra:
        payload.update(extra)
    return payload


def _estimate_eta(
    *,
    completed: int,
    total: int,
    started_at: float | None,
) -> float | None:
    """Return estimated seconds remaining, or None if not yet calculable.

    Uses a simple linear estimate: avg_time_per_item * remaining_items.
    Returns None when there are no completed items or no start time.
    """
    if completed <= 0 or total <= 0 or started_at is None:
        return None
    elapsed = time.time() - started_at
    if elapsed <= 0:
        return None
    avg_per_item = elapsed / completed
    remaining = total - completed
    return round(avg_per_item * remaining, 1)


# ---------------------------------------------------------------------------
# Publisher
# ---------------------------------------------------------------------------


class ProgressBus:
    """Publishes run progress to Redis pub/sub.

    Usage::

        bus = ProgressBus()
        await bus.publish(run_id="run-123", payload=build_payload(...))

    When Redis is not configured the publish call is a no-op and logs a
    debug message instead of raising.
    """

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis_url = redis_url or _get_redis_url()

    @staticmethod
    def channel_name(run_id: str) -> str:
        """Return the pub/sub channel name for a given run."""
        from app.core.settings import get_settings
        base = get_settings().redis.progress_channel
        return f"{base}:{run_id}"

    async def publish(self, run_id: str, payload: dict[str, Any]) -> None:
        """Publish *payload* as JSON to the run's progress channel.

        Silently no-ops when Redis is unavailable (logs warning).
        """
        if not self._redis_url:
            logger.debug(
                "ProgressBus: Redis not configured, skipping publish for run %s", run_id
            )
            return

        channel = self.channel_name(run_id)
        message = json.dumps(payload, default=str)

        try:
            import redis.asyncio as aioredis  # type: ignore[import-untyped]

            client = aioredis.from_url(
                self._redis_url, encoding="utf-8", decode_responses=True
            )
            try:
                await client.publish(channel, message)
            finally:
                await client.aclose()
        except Exception:
            logger.warning(
                "ProgressBus: failed to publish progress for run %s", run_id, exc_info=True
            )

    async def publish_complete(self, run_id: str, metrics: dict[str, Any]) -> None:
        """Publish a terminal COMPLETE message."""
        payload = build_payload(
            run_id=run_id,
            status="COMPLETE",
            completed=0,
            total=0,
            extra={"metrics": metrics},
        )
        await self.publish(run_id, payload)

    async def publish_failed(self, run_id: str, error: str) -> None:
        """Publish a terminal FAILED message."""
        payload = build_payload(
            run_id=run_id,
            status="FAILED",
            completed=0,
            total=0,
            extra={"error": error},
        )
        await self.publish(run_id, payload)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_redis_url() -> str | None:
    """Return the configured Redis URL, or None when Redis is disabled."""
    try:
        from app.core.settings import get_settings
        s = get_settings()
        return s.redis.url if s.redis.enabled else None
    except Exception:
        return None
