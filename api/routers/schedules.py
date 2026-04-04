"""Scheduled evaluation management endpoints — Phase 3 P3-069.

Routes:
  POST   /api/v1/schedules/trigger/daily      — manually trigger daily schedule
  POST   /api/v1/schedules/trigger/weekly     — manually trigger weekly schedule
  POST   /api/v1/schedules/trigger/model      — trigger eval for a specific model version
  POST   /api/v1/schedules/alert-check        — run SLA check + alert dispatch for a run
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from api.deps import get_current_org
from app.models.db_models import Organization
from app.services.rbac import Role, require_org_permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/schedules", tags=["schedules"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class ModelVersionTriggerRequest(BaseModel):
    model_name: str = Field(..., description="Model name that was updated.")
    model_type: str = Field(default="openai")
    domain: str = Field(default="general")
    eval_mode: str = Field(default="balanced")
    alert_channels: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Alert channel configs (type + channel-specific keys).",
    )


class AlertCheckRequest(BaseModel):
    run_id: str
    model_name: str
    metrics: dict[str, Any]
    alert_channels: list[dict[str, Any]] = Field(default_factory=list)
    extra_sla_rules: dict[str, Any] = Field(default_factory=dict)


class TriggerResponse(BaseModel):
    task_id: str
    status: str = "enqueued"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/trigger/daily",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Manually trigger the daily scheduled evaluation batch",
)
async def trigger_daily(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> TriggerResponse:
    from app.tasks.scheduled_tasks import run_daily_scheduled_evaluations

    result = run_daily_scheduled_evaluations.apply_async()
    return TriggerResponse(task_id=result.id or "eager")


@router.post(
    "/trigger/weekly",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Manually trigger the weekly scheduled evaluation batch",
)
async def trigger_weekly(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> TriggerResponse:
    from app.tasks.scheduled_tasks import run_weekly_scheduled_evaluations

    result = run_weekly_scheduled_evaluations.apply_async()
    return TriggerResponse(task_id=result.id or "eager")


@router.post(
    "/trigger/model",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger an evaluation for a newly deployed model version",
)
async def trigger_model_version(
    body: ModelVersionTriggerRequest,
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> dict[str, Any]:
    from app.tasks.scheduled_tasks import run_model_version_triggered_eval

    result = run_model_version_triggered_eval.apply_async(
        kwargs={
            "org_id": current_org.id,
            "model_name": body.model_name,
            "model_type": body.model_type,
            "domain": body.domain,
            "eval_mode": body.eval_mode,
            "alert_channels": body.alert_channels,
        }
    )
    return {"task_id": result.id or "eager", "status": "enqueued"}


@router.post(
    "/alert-check",
    summary="Run SLA check on provided metrics and dispatch alerts",
)
async def alert_check(
    body: AlertCheckRequest,
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> dict[str, Any]:
    from app.tasks.scheduled_tasks import check_run_sla_and_alert

    result = check_run_sla_and_alert.apply_async(
        kwargs={
            "run_id": body.run_id,
            "org_id": current_org.id,
            "model_name": body.model_name,
            "metrics": body.metrics,
            "alert_channels": body.alert_channels,
            "extra_sla_rules": body.extra_sla_rules,
        }
    )
    return {"task_id": result.id or "eager", "status": "enqueued"}
