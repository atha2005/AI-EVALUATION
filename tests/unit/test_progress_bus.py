"""P3-021 – Unit tests for the Redis progress publisher."""

from __future__ import annotations

import asyncio
import json
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.progress_bus import (
    ProgressBus,
    _estimate_eta,
    build_payload,
)


# ---------------------------------------------------------------------------
# Payload shape tests
# ---------------------------------------------------------------------------


class TestBuildPayload:
    def test_required_fields_present(self):
        p = build_payload(run_id="r1", status="EXECUTING", completed=3, total=10)
        assert p["run_id"] == "r1"
        assert p["status"] == "EXECUTING"
        assert p["completed"] == 3
        assert p["total"] == 10
        assert "percent" in p
        assert "eta_seconds" in p
        assert "ts" in p

    def test_percent_calculation(self):
        p = build_payload(run_id="r", status="EXECUTING", completed=5, total=20)
        assert p["percent"] == 25.0

    def test_percent_zero_when_no_total(self):
        p = build_payload(run_id="r", status="PENDING", completed=0, total=0)
        assert p["percent"] == 0.0

    def test_percent_full(self):
        p = build_payload(run_id="r", status="COMPLETE", completed=10, total=10)
        assert p["percent"] == 100.0

    def test_latest_result_summary_included(self):
        p = build_payload(
            run_id="r", status="EXECUTING", completed=1, total=5,
            latest_result_summary="pass: answer is correct",
        )
        assert p["latest_result_summary"] == "pass: answer is correct"

    def test_extra_keys_merged(self):
        p = build_payload(
            run_id="r", status="COMPLETE", completed=10, total=10,
            extra={"metrics": {"trust_score": 88.0}},
        )
        assert p["metrics"] == {"trust_score": 88.0}

    def test_ts_is_recent_float(self):
        before = time.time()
        p = build_payload(run_id="r", status="EXECUTING", completed=1, total=5)
        after = time.time()
        assert before <= p["ts"] <= after


# ---------------------------------------------------------------------------
# ETA calculation tests
# ---------------------------------------------------------------------------


class TestEstimateEta:
    def test_none_when_no_completed(self):
        assert _estimate_eta(completed=0, total=10, started_at=time.time() - 5) is None

    def test_none_when_no_start_time(self):
        assert _estimate_eta(completed=5, total=10, started_at=None) is None

    def test_none_when_no_total(self):
        assert _estimate_eta(completed=0, total=0, started_at=time.time() - 5) is None

    def test_linear_estimate(self):
        # 5 items done in 10 seconds → avg 2s/item; 5 remaining → ETA ≈ 10s
        started = time.time() - 10
        eta = _estimate_eta(completed=5, total=10, started_at=started)
        assert eta is not None
        assert 8 <= eta <= 12  # allow slight timing jitter

    def test_eta_zero_when_complete(self):
        # All done, no remaining items
        started = time.time() - 10
        eta = _estimate_eta(completed=10, total=10, started_at=started)
        assert eta == 0.0


# ---------------------------------------------------------------------------
# ProgressBus publish tests
# ---------------------------------------------------------------------------


class TestProgressBus:
    def test_channel_name_includes_run_id(self):
        channel = ProgressBus.channel_name("run-abc")
        assert "run-abc" in channel
        assert "phase3:progress" in channel

    def test_no_op_when_redis_url_none(self):
        """When redis_url is None, publish must not raise."""
        bus = ProgressBus(redis_url=None)
        payload = build_payload(run_id="r", status="EXECUTING", completed=1, total=5)
        asyncio.run(bus.publish("r", payload))  # must not raise

    def test_publish_sends_json_to_correct_channel(self):
        """When Redis client is available, publish calls client.publish."""
        async def _test():
            mock_client = AsyncMock()
            mock_from_url = MagicMock(return_value=mock_client)

            with patch("redis.asyncio.from_url", mock_from_url):
                bus = ProgressBus(redis_url="redis://localhost:6379/0")
                payload = build_payload(
                    run_id="run-999", status="EXECUTING", completed=2, total=10
                )
                await bus.publish("run-999", payload)

            mock_client.publish.assert_awaited_once()
            channel_arg, message_arg = mock_client.publish.call_args[0]
            assert "run-999" in channel_arg
            decoded = json.loads(message_arg)
            assert decoded["run_id"] == "run-999"
            assert decoded["completed"] == 2

        asyncio.run(_test())

    def test_publish_complete_sets_status(self):
        """publish_complete sends COMPLETE status payload."""
        async def _test():
            mock_client = AsyncMock()
            with patch("redis.asyncio.from_url", return_value=mock_client):
                bus = ProgressBus(redis_url="redis://localhost:6379/0")
                await bus.publish_complete("run-1", metrics={"trust_score": 91.0})

            _, message_arg = mock_client.publish.call_args[0]
            decoded = json.loads(message_arg)
            assert decoded["status"] == "COMPLETE"
            assert decoded["metrics"]["trust_score"] == 91.0

        asyncio.run(_test())

    def test_publish_failed_sets_error(self):
        """publish_failed sends FAILED status payload with error field."""
        async def _test():
            mock_client = AsyncMock()
            with patch("redis.asyncio.from_url", return_value=mock_client):
                bus = ProgressBus(redis_url="redis://localhost:6379/0")
                await bus.publish_failed("run-2", error="boom")

            _, message_arg = mock_client.publish.call_args[0]
            decoded = json.loads(message_arg)
            assert decoded["status"] == "FAILED"
            assert decoded["error"] == "boom"

        asyncio.run(_test())

    def test_publish_silently_ignores_redis_error(self):
        """If Redis raises, publish logs a warning but does not propagate."""
        async def _test():
            mock_client = AsyncMock()
            mock_client.publish.side_effect = ConnectionError("refused")
            with patch("redis.asyncio.from_url", return_value=mock_client):
                bus = ProgressBus(redis_url="redis://localhost:6379/0")
                # Must not raise even though Redis errored
                await bus.publish("run-3", {"run_id": "run-3", "status": "EXECUTING"})

        asyncio.run(_test())
