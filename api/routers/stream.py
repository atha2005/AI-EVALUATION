"""P3-023: WebSocket progress stream for live run updates.

Exposes:
    WS /api/v1/ws/runs/{run_id}/progress

The endpoint subscribes to the Redis pub/sub channel for the given run and
forwards every progress payload to the WebSocket client until:
  - The run reaches a terminal state (COMPLETE or FAILED).
  - The client disconnects.
  - The connection is idle for longer than the heartbeat timeout.

When Redis is not configured the endpoint sends a single status snapshot
from the database and then closes the connection gracefully.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, WebSocketException
from starlette import status as ws_status

logger = logging.getLogger(__name__)

router = APIRouter(tags=["stream"])

TERMINAL_STATUSES = frozenset({"COMPLETE", "FAILED"})


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------


@router.websocket("/api/v1/ws/runs/{run_id}/progress")
async def ws_run_progress(websocket: WebSocket, run_id: str) -> None:
    """Stream progress updates for *run_id* over WebSocket.

    Query parameters
    ----------------
    org_id : str
        The caller's organization ID.  Passed as a query param because
        the WebSocket handshake does not support custom headers reliably
        in all browsers.  Will be replaced by a token-based approach when
        Clerk auth (P3-013) is in place.

    Protocol
    --------
    - Server sends JSON progress payloads as text frames.
    - Server sends ``{"type": "ping"}`` heartbeat frames periodically.
    - Server closes the connection after a terminal COMPLETE or FAILED
      payload is sent.
    - Client may close at any time; the server handles the disconnect.
    """
    org_id: str | None = websocket.query_params.get("org_id")
    if not org_id:
        await websocket.close(code=ws_status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()

    try:
        from app.core.settings import get_settings
        s = get_settings()

        if s.redis.enabled and s.redis.url:
            await _stream_from_redis(websocket, run_id=run_id, org_id=org_id, settings=s)
        else:
            await _stream_from_db_only(websocket, run_id=run_id, org_id=org_id)
    except WebSocketDisconnect:
        logger.debug("WebSocket client disconnected for run %s", run_id)
    except Exception:
        logger.exception("Unexpected error in WebSocket for run %s", run_id)
        try:
            await websocket.close(code=ws_status.WS_1011_INTERNAL_ERROR)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Redis-backed streaming
# ---------------------------------------------------------------------------


async def _stream_from_redis(
    websocket: WebSocket,
    *,
    run_id: str,
    org_id: str,
    settings: Any,
) -> None:
    """Subscribe to the Redis pub/sub channel and forward messages."""
    import redis.asyncio as aioredis  # type: ignore[import-untyped]

    from app.services.progress_bus import ProgressBus

    channel = ProgressBus.channel_name(run_id)
    heartbeat_interval = settings.websocket.heartbeat_interval_seconds

    client = aioredis.from_url(
        settings.redis.url, encoding="utf-8", decode_responses=True
    )
    pubsub = client.pubsub()
    await pubsub.subscribe(channel)

    try:
        while True:
            # Wait for next message with a heartbeat timeout
            try:
                message = await asyncio.wait_for(
                    pubsub.get_message(ignore_subscribe_messages=True, timeout=0.1),
                    timeout=heartbeat_interval,
                )
            except asyncio.TimeoutError:
                # Send heartbeat so the client knows we're alive
                await websocket.send_text(json.dumps({"type": "ping"}))
                continue

            if message is None:
                await asyncio.sleep(0.05)
                continue

            if message.get("type") != "message":
                continue

            data = message.get("data", "")
            try:
                payload = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                continue

            await websocket.send_text(json.dumps(payload))

            # Close after a terminal status
            if payload.get("status") in TERMINAL_STATUSES:
                await websocket.close()
                return

    finally:
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        await client.aclose()


# ---------------------------------------------------------------------------
# DB-only fallback (no Redis)
# ---------------------------------------------------------------------------


async def _stream_from_db_only(
    websocket: WebSocket,
    *,
    run_id: str,
    org_id: str,
) -> None:
    """When Redis is unavailable, send a single DB snapshot and close."""
    try:
        from app.database import get_session_factory
        from app.repositories.organization_repository import OrganizationRepository
        from app.repositories.run_repository import RunRepository

        factory = get_session_factory()
        async with factory() as session:
            org = await OrganizationRepository(session).get_by_id(org_id)
            if org is None:
                await websocket.send_text(
                    json.dumps({"error": "Organization not found", "run_id": run_id})
                )
                await websocket.close()
                return

            run = await RunRepository(session).get_by_run_id(org.id, run_id)
            if run is None:
                await websocket.send_text(
                    json.dumps({"error": f"Run {run_id!r} not found", "run_id": run_id})
                )
                await websocket.close()
                return

            is_done = run.status in TERMINAL_STATUSES
            payload = {
                "run_id": run_id,
                "status": run.status,
                "completed": 0,
                "total": 0,
                "percent": 100.0 if is_done else 0.0,
                "eta_seconds": None,
                "latest_result_summary": None,
                "metrics": run.metrics or {},
                "source": "db_fallback",
            }
            await websocket.send_text(json.dumps(payload))

    except Exception:
        logger.exception("DB fallback failed for run %s", run_id)

    await websocket.close()
