"""Run-related endpoints.

Registers routes under /api/v1/runs:
  POST   /api/v1/runs                    — create run + enqueue Celery task
  GET    /api/v1/runs/{run_id}           — run status + metrics from DB
  GET    /api/v1/runs/{run_id}/progress  — live progress from DB + Redis cache
  GET    /api/v1/runs                    — paginated list (legacy + v1)

Legacy /api/runs aliases are preserved as thin wrappers via _register().

Note: org_id is read from the ``X-Org-Id`` header.  This is a placeholder
until the Clerk-backed auth middleware (P3-013) replaces it.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

router = APIRouter(tags=["runs"])


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------


def get_org_id(x_org_id: str = Header(..., alias="X-Org-Id")) -> str:
    """Extract verified org_id from request header.

    TODO: Replace with Clerk JWT middleware once P3-013 is complete.
    """
    if not x_org_id or not x_org_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-Org-Id header is required",
        )
    return x_org_id.strip()


async def get_db() -> Any:
    """FastAPI dependency: yield an async DB session, or 503 when DB is off."""
    try:
        from app.database import get_db as _get_db
        async for session in _get_db():
            yield session
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database not available: {exc}",
        ) from exc


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------


class CreateRunRequest(BaseModel):
    model_type: str = Field(..., description="Provider type, e.g. 'openai'")
    model_name: str = Field(..., description="Model identifier")
    domain: str = Field(default="general")
    eval_mode: str = Field(default="balanced")


class RunResponse(BaseModel):
    run_id: str
    status: str
    model_name: str
    domain: str | None
    eval_mode: str
    metrics: dict[str, Any]
    error_message: str | None
    created_at: str
    completed_at: str | None


class ProgressResponse(BaseModel):
    run_id: str
    status: str
    completed: int
    total: int
    percent: float
    eta_seconds: float | None
    latest_result_summary: str | None
    metrics: dict[str, Any]


# ---------------------------------------------------------------------------
# New v1 endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/api/v1/runs",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Create an evaluation run and enqueue it",
)
async def create_run(
    body: CreateRunRequest,
    org_id: str = Depends(get_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create an EvalRun row and enqueue the Celery evaluation task.

    Returns immediately with the run_id and QUEUED status.
    """
    from app.repositories.organization_repository import OrganizationRepository
    from app.repositories.run_repository import RunRepository

    # Ensure the org exists; if not, create a stub (real orgs come from Clerk)
    org_repo = OrganizationRepository(db)
    org = await org_repo.get_by_id(org_id)
    if org is None:
        raise HTTPException(status_code=404, detail=f"Organization {org_id!r} not found")

    run_id = str(uuid.uuid4())
    run_repo = RunRepository(db)
    run = await run_repo.create(
        org_id=org.id,
        run_id=run_id,
        model_name=body.model_name,
        domain=body.domain,
        eval_mode=body.eval_mode,
        status="PENDING",
    )
    await db.commit()

    # Enqueue the Celery task (may be eager in tests)
    try:
        from app.tasks.eval_tasks import run_evaluation_task

        run_evaluation_task.apply_async(
            kwargs={
                "org_id": org.id,
                "run_id": run_id,
                "config": {
                    "model_type": body.model_type,
                    "model_name": body.model_name,
                    "domain": body.domain,
                    "eval_mode": body.eval_mode,
                },
            }
        )
    except Exception as exc:
        logger.warning("Failed to enqueue evaluation task for run %s: %s", run_id, exc)
        # Don't 500 — run is persisted; operator can re-queue

    return {
        "run_id": run_id,
        "status": run.status,
        "queued": True,
        "org_id": org.id,
    }


@router.get(
    "/api/v1/runs/{run_id}",
    summary="Fetch run status and metrics from the database",
)
async def get_run(
    run_id: str,
    org_id: str = Depends(get_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return the current EvalRun record for *run_id*.

    Raises 404 when the run is not found for the caller's org.
    """
    from app.repositories.organization_repository import OrganizationRepository
    from app.repositories.run_repository import RunRepository

    org = await OrganizationRepository(db).get_by_id(org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    run = await RunRepository(db).get_by_run_id(org.id, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found")

    return {
        "run_id": run.run_id,
        "status": run.status,
        "model_name": run.model_name,
        "domain": run.domain,
        "eval_mode": run.eval_mode,
        "metrics": run.metrics or {},
        "error_message": run.error_message,
        "created_at": run.created_at.isoformat(),
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
    }


@router.get(
    "/api/v1/runs/{run_id}/progress",
    summary="Fetch live progress for an in-flight run",
)
async def get_run_progress(
    run_id: str,
    org_id: str = Depends(get_org_id),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return progress for *run_id* by merging DB state with the latest
    Redis pub/sub snapshot (if available).

    Falls back to DB-only data when Redis is not configured.
    """
    from app.repositories.organization_repository import OrganizationRepository
    from app.repositories.run_repository import RunRepository

    org = await OrganizationRepository(db).get_by_id(org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    run = await RunRepository(db).get_by_run_id(org.id, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run {run_id!r} not found")

    # Attempt to fetch the latest progress snapshot from Redis
    redis_progress = await _get_redis_progress(run_id)

    if redis_progress is not None:
        return {
            "run_id": run_id,
            "status": run.status,
            "completed": redis_progress.get("completed", 0),
            "total": redis_progress.get("total", 0),
            "percent": redis_progress.get("percent", 0.0),
            "eta_seconds": redis_progress.get("eta_seconds"),
            "latest_result_summary": redis_progress.get("latest_result_summary"),
            "metrics": run.metrics or {},
        }

    # Redis not available — derive from DB status
    is_done = run.status in ("COMPLETE", "FAILED")
    return {
        "run_id": run_id,
        "status": run.status,
        "completed": 0,
        "total": 0,
        "percent": 100.0 if is_done else 0.0,
        "eta_seconds": None,
        "latest_result_summary": None,
        "metrics": run.metrics or {},
    }


# ---------------------------------------------------------------------------
# Redis helper
# ---------------------------------------------------------------------------


async def _get_redis_progress(run_id: str) -> dict[str, Any] | None:
    """Fetch the latest cached progress snapshot from Redis, or None."""
    try:
        from app.core.settings import get_settings
        from app.services.progress_bus import ProgressBus

        s = get_settings()
        if not s.redis.enabled or not s.redis.url:
            return None

        import redis.asyncio as aioredis  # type: ignore[import-untyped]

        client = aioredis.from_url(s.redis.url, encoding="utf-8", decode_responses=True)
        try:
            # We store a cached snapshot in a key alongside pub/sub
            cache_key = f"{ProgressBus.channel_name(run_id)}:latest"
            raw = await client.get(cache_key)
            if raw:
                return json.loads(raw)
        finally:
            await client.aclose()
    except Exception:
        logger.debug("Could not fetch Redis progress for run %s", run_id, exc_info=True)
    return None


# ---------------------------------------------------------------------------
# Legacy compatibility aliases — called from api/main.py at startup
# ---------------------------------------------------------------------------


def _register(main_app_module):
    """Attach v1 alias routes using the handler functions from api/main.py.

    Called at application startup from api/main.py after the handler
    functions are defined.
    """
    router.add_api_route(
        "/api/v1/runs",
        main_app_module.list_runs,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/runs/{run_id}/report",
        main_app_module.get_run_report,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/evaluate",
        main_app_module.queue_evaluation,
        methods=["POST"],
        response_model=None,
    )
