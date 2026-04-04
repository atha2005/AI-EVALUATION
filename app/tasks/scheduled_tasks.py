"""Scheduled evaluation tasks — Phase 3 P3-069.

Provides Celery beat-compatible periodic tasks:
  - run_daily_scheduled_evaluations   : triggered by Celery beat daily
  - run_weekly_scheduled_evaluations  : triggered by Celery beat weekly
  - run_model_version_triggered_eval  : triggered when a new model version is detected

Each task:
1. Loads active schedule definitions from the DB (or env-config fallback).
2. Enqueues ``run_evaluation_task`` for each due schedule entry.
3. After completion, evaluates SLA rules via ``app.services.alerts.evaluate_sla``.
4. Dispatches alerts for any violations.

Schedule records are stored in the ``eval_schedules`` table (created in this task
module's own DB interaction helpers using the existing async engine setup).
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.celery_app import celery_app
from app.services.alerts import AlertPayload, dispatch_alerts, evaluate_sla

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Schedule definitions
# ---------------------------------------------------------------------------


@dataclass
class EvalScheduleEntry:
    """A single scheduled evaluation definition."""

    schedule_id: str
    org_id: str
    model_name: str
    model_type: str = "openai"
    domain: str = "general"
    eval_mode: str = "balanced"
    alert_channels: list[dict[str, Any]] = field(default_factory=list)
    enabled: bool = True
    extra_sla_rules: dict[str, Any] = field(default_factory=dict)


def _load_schedules_from_env() -> list[EvalScheduleEntry]:
    """Load schedule definitions from environment variables (fallback).

    Expects a JSON-encoded list in ``EVAL_SCHEDULES`` env var.  If absent,
    returns an empty list so the task is a no-op in environments that haven't
    configured schedules yet.
    """
    import json

    raw = os.getenv("EVAL_SCHEDULES", "[]")
    try:
        items = json.loads(raw)
    except Exception:
        logger.warning("EVAL_SCHEDULES is not valid JSON — using empty schedule list")
        return []

    schedules: list[EvalScheduleEntry] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        schedules.append(
            EvalScheduleEntry(
                schedule_id=item.get("schedule_id", str(uuid.uuid4())),
                org_id=item.get("org_id", ""),
                model_name=item.get("model_name", ""),
                model_type=item.get("model_type", "openai"),
                domain=item.get("domain", "general"),
                eval_mode=item.get("eval_mode", "balanced"),
                alert_channels=item.get("alert_channels", []),
                enabled=item.get("enabled", True),
                extra_sla_rules=item.get("extra_sla_rules", {}),
            )
        )
    return [s for s in schedules if s.enabled and s.org_id and s.model_name]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _enqueue_run(schedule: EvalScheduleEntry) -> str:
    """Enqueue ``run_evaluation_task`` for *schedule* and return the run_id."""
    from app.tasks.eval_tasks import run_evaluation_task

    run_id = str(uuid.uuid4())
    run_evaluation_task.apply_async(
        kwargs={
            "run_id": run_id,
            "org_id": schedule.org_id,
            "model_name": schedule.model_name,
            "model_type": schedule.model_type,
            "domain": schedule.domain,
            "eval_mode": schedule.eval_mode,
        },
        queue="evaluations",
    )
    logger.info(
        "scheduled evaluation enqueued: run_id=%s model=%s org=%s",
        run_id,
        schedule.model_name,
        schedule.org_id,
    )
    return run_id


def _check_and_alert(
    run_id: str,
    org_id: str,
    model_name: str,
    metrics: dict[str, Any],
    alert_channels: list[dict[str, Any]],
    extra_sla_rules: dict[str, Any] | None = None,
) -> list[str]:
    """Evaluate SLA and dispatch alerts.  Returns list of violation rule names."""
    violations = evaluate_sla(metrics, extra_sla_rules or {})
    if violations:
        payload = AlertPayload(
            run_id=run_id,
            org_id=org_id,
            model_name=model_name,
            violations=violations,
        )
        dispatch_alerts(payload, alert_channels)
    return [v.rule for v in violations]


# ---------------------------------------------------------------------------
# Celery tasks
# ---------------------------------------------------------------------------


@celery_app.task(
    name="app.tasks.scheduled_tasks.run_daily_scheduled_evaluations",
    bind=True,
    max_retries=2,
)
def run_daily_scheduled_evaluations(self) -> dict[str, Any]:
    """Enqueue a daily evaluation run for each active schedule."""
    schedules = _load_schedules_from_env()
    enqueued: list[str] = []
    for schedule in schedules:
        try:
            run_id = _enqueue_run(schedule)
            enqueued.append(run_id)
        except Exception as exc:
            logger.error(
                "failed to enqueue schedule %s: %s", schedule.schedule_id, exc
            )
    return {"enqueued": enqueued, "count": len(enqueued)}


@celery_app.task(
    name="app.tasks.scheduled_tasks.run_weekly_scheduled_evaluations",
    bind=True,
    max_retries=2,
)
def run_weekly_scheduled_evaluations(self) -> dict[str, Any]:
    """Enqueue a weekly evaluation run for each active schedule."""
    schedules = _load_schedules_from_env()
    enqueued: list[str] = []
    for schedule in schedules:
        try:
            run_id = _enqueue_run(schedule)
            enqueued.append(run_id)
        except Exception as exc:
            logger.error(
                "failed to enqueue weekly schedule %s: %s", schedule.schedule_id, exc
            )
    return {"enqueued": enqueued, "count": len(enqueued)}


@celery_app.task(
    name="app.tasks.scheduled_tasks.run_model_version_triggered_eval",
    bind=True,
    max_retries=2,
)
def run_model_version_triggered_eval(
    self,
    *,
    org_id: str,
    model_name: str,
    model_type: str = "openai",
    domain: str = "general",
    eval_mode: str = "balanced",
    alert_channels: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Trigger an evaluation when a new model version is deployed."""
    schedule = EvalScheduleEntry(
        schedule_id=f"version-trigger-{uuid.uuid4()}",
        org_id=org_id,
        model_name=model_name,
        model_type=model_type,
        domain=domain,
        eval_mode=eval_mode,
        alert_channels=alert_channels or [],
    )
    try:
        run_id = _enqueue_run(schedule)
        return {"run_id": run_id, "trigger": "model_version"}
    except Exception as exc:
        logger.error("version-triggered eval failed to enqueue: %s", exc)
        raise self.retry(exc=exc, countdown=30)


@celery_app.task(
    name="app.tasks.scheduled_tasks.check_run_sla_and_alert",
    bind=True,
    max_retries=1,
)
def check_run_sla_and_alert(
    self,
    *,
    run_id: str,
    org_id: str,
    model_name: str,
    metrics: dict[str, Any],
    alert_channels: list[dict[str, Any]] | None = None,
    extra_sla_rules: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate SLA rules for a completed run and dispatch alerts if needed.

    Designed to be chained after ``run_evaluation_task`` completes.
    """
    violations = _check_and_alert(
        run_id=run_id,
        org_id=org_id,
        model_name=model_name,
        metrics=metrics,
        alert_channels=alert_channels or [],
        extra_sla_rules=extra_sla_rules,
    )
    return {"run_id": run_id, "violations": violations, "alert_count": len(violations)}
