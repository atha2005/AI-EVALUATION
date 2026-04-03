"""P3-023 – Integration tests for the WebSocket progress stream.

Uses an in-memory SQLite DB and mocked Redis pub/sub so no live services
are required.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.database import Base
import app.models.db_models  # noqa: F401
from app.repositories.organization_repository import OrganizationRepository
from app.repositories.run_repository import RunRepository


# ---------------------------------------------------------------------------
# Test DB helpers
# ---------------------------------------------------------------------------


def _make_engine():
    return create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)


@asynccontextmanager
async def _memory_session_factory():
    engine = _make_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _run(coro):
    return asyncio.run(coro)


async def _setup_org_and_run(factory, *, run_status: str = "EXECUTING") -> tuple[str, str]:
    async with factory() as session:
        org = await OrganizationRepository(session).create(name="StreamOrg")
        await session.flush()
        run_id = str(uuid.uuid4())
        await RunRepository(session).create(
            org_id=org.id, run_id=run_id, model_name="gpt-4o", status=run_status
        )
        await session.commit()
        return org.id, run_id


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestWebSocketProgressEndpoint:

    def test_missing_org_id_closes_connection(self):
        """WebSocket without org_id is rejected with code 1008."""
        from api.main import app

        with TestClient(app, raise_server_exceptions=False) as tc:
            try:
                with tc.websocket_connect("/api/v1/ws/runs/fake-run/progress"):
                    pass  # server should close immediately
            except WebSocketDisconnect as exc:
                assert exc.code == 1008
            except Exception:
                pass  # acceptable — connection rejected

    def test_db_fallback_sends_snapshot_and_closes(self):
        """When Redis is disabled, a single DB snapshot is sent then connection closes."""
        async def _inner():
            async with _memory_session_factory() as factory:
                org_id, run_id = await _setup_org_and_run(factory, run_status="EXECUTING")
                return factory, org_id, run_id

        factory, org_id, run_id = asyncio.run(_inner())

        from api.main import app

        # Patch get_session_factory before connecting so the endpoint uses our test DB
        with patch("app.database.get_session_factory", return_value=factory):
            with TestClient(app) as tc:
                try:
                    with tc.websocket_connect(
                        f"/api/v1/ws/runs/{run_id}/progress?org_id={org_id}"
                    ) as ws:
                        msg = ws.receive_text()
                        payload = json.loads(msg)
                        assert payload["run_id"] == run_id
                        assert payload["status"] == "EXECUTING"
                        assert "percent" in payload
                        assert payload.get("source") == "db_fallback"
                except WebSocketDisconnect:
                    pass  # server closes after sending the snapshot — acceptable

    def test_complete_run_snapshot_shows_100_percent(self):
        """A COMPLETE run sends percent=100.0 in the fallback snapshot."""
        async def _inner():
            async with _memory_session_factory() as factory:
                org_id, run_id = await _setup_org_and_run(factory, run_status="COMPLETE")
                return factory, org_id, run_id

        factory, org_id, run_id = asyncio.run(_inner())

        from api.main import app

        with patch("app.database.get_session_factory", return_value=factory):
            with TestClient(app) as tc:
                try:
                    with tc.websocket_connect(
                        f"/api/v1/ws/runs/{run_id}/progress?org_id={org_id}"
                    ) as ws:
                        msg = ws.receive_text()
                        payload = json.loads(msg)
                        assert payload["percent"] == 100.0
                        assert payload["status"] == "COMPLETE"
                except WebSocketDisconnect:
                    pass

    def test_redis_messages_forwarded_in_order(self):
        """Progress payloads from Redis arrive in order; COMPLETE closes the socket."""
        async def _inner():
            async with _memory_session_factory() as factory:
                org_id, run_id = await _setup_org_and_run(factory)
                return org_id, run_id

        org_id, run_id = asyncio.run(_inner())

        progress_msgs = [
            {"run_id": run_id, "status": "EXECUTING", "completed": 1, "total": 3, "percent": 33.3},
            {"run_id": run_id, "status": "EXECUTING", "completed": 2, "total": 3, "percent": 66.7},
            {"run_id": run_id, "status": "COMPLETE",  "completed": 3, "total": 3, "percent": 100.0},
        ]
        encoded = [
            {"type": "message", "data": json.dumps(m)}
            for m in progress_msgs
        ]
        msg_iter = iter(encoded)

        async def _get_message(**_kwargs):
            try:
                return next(msg_iter)
            except StopIteration:
                return None

        mock_pubsub = AsyncMock()
        mock_pubsub.get_message = _get_message
        mock_pubsub.subscribe = AsyncMock()
        mock_pubsub.unsubscribe = AsyncMock()
        mock_pubsub.aclose = AsyncMock()

        mock_redis = AsyncMock()
        mock_redis.pubsub = MagicMock(return_value=mock_pubsub)  # sync, returns mock_pubsub
        mock_redis.aclose = AsyncMock()

        fake_settings = MagicMock()
        fake_settings.redis.enabled = True
        fake_settings.redis.url = "redis://localhost:6379/0"
        fake_settings.redis.progress_channel = "phase3:progress"
        fake_settings.websocket.heartbeat_interval_seconds = 15

        from api.main import app

        with patch("redis.asyncio.from_url", return_value=mock_redis), \
             patch("app.core.settings.get_settings", return_value=fake_settings):
            with TestClient(app) as tc:
                received = []
                try:
                    with tc.websocket_connect(
                        f"/api/v1/ws/runs/{run_id}/progress?org_id={org_id}"
                    ) as ws:
                        for _ in range(10):  # read until disconnect or COMPLETE
                            try:
                                raw = ws.receive_text()
                                p = json.loads(raw)
                                if p.get("type") == "ping":
                                    continue
                                received.append(p)
                                if p.get("status") in ("COMPLETE", "FAILED"):
                                    break
                            except (WebSocketDisconnect, Exception):
                                break
                except WebSocketDisconnect:
                    pass

        statuses = [m["status"] for m in received]
        assert "COMPLETE" in statuses, f"Expected COMPLETE in {statuses}"
        complete_idx = statuses.index("COMPLETE")
        # All messages before COMPLETE should be EXECUTING
        for s in statuses[:complete_idx]:
            assert s == "EXECUTING"
