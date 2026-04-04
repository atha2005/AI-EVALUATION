"""Admin reporting and usage/billing dashboard feeds — Phase 3 P3-072.

Routes (all require billing:manage or settings:admin permissions — owner/admin only):
  GET /api/v1/admin/usage/current      — current billing period usage summary
  GET /api/v1/admin/usage/history      — monthly aggregate history
  GET /api/v1/admin/billing            — current subscription / plan state
  GET /api/v1/admin/plan-limits        — plan limits and remaining quota
  GET /api/v1/admin/summary            — combined usage+billing summary for dashboard

Member-accessible (role: viewer+):
  GET /api/v1/admin/org-stats          — non-sensitive org-level statistics
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_org
from app.database import get_db
from app.models.db_models import Organization
from app.repositories.billing_repository import BillingRepository
from app.repositories.usage_repository import UsageRepository
from app.services.rbac import Role, require_org_permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])

# ---------------------------------------------------------------------------
# Default plan limits
# ---------------------------------------------------------------------------

_PLAN_LIMITS: dict[str, dict[str, Any]] = {
    "free": {
        "eval_runs_per_month": 10,
        "test_cases_per_run": 50,
        "api_requests_per_month": 1000,
        "storage_bytes": 100 * 1024 * 1024,      # 100 MB
        "judge_calls_per_month": 100,
    },
    "pro": {
        "eval_runs_per_month": 200,
        "test_cases_per_run": 500,
        "api_requests_per_month": 20000,
        "storage_bytes": 5 * 1024 * 1024 * 1024,  # 5 GB
        "judge_calls_per_month": 5000,
    },
    "enterprise": {
        "eval_runs_per_month": -1,    # unlimited
        "test_cases_per_run": -1,
        "api_requests_per_month": -1,
        "storage_bytes": -1,
        "judge_calls_per_month": -1,
    },
}


def _current_period() -> str:
    """Return the current billing period as YYYY-MM."""
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _remaining(used: int, limit: int) -> int | None:
    if limit == -1:
        return None  # unlimited
    return max(0, limit - used)


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------


class UsageSummary(BaseModel):
    billing_period: str
    eval_runs: int
    test_cases_executed: int
    judge_calls: int
    storage_bytes: int
    api_requests: int
    llm_tokens_consumed: int


class PlanLimits(BaseModel):
    plan: str
    limits: dict[str, Any]
    remaining: dict[str, Any]
    current_usage: UsageSummary


class BillingState(BaseModel):
    plan: str
    status: str
    provider: str | None
    current_period_start: str | None
    current_period_end: str | None
    external_subscription_id: str | None


class AdminSummary(BaseModel):
    org_id: str
    usage: UsageSummary
    billing: BillingState
    plan_limits: dict[str, Any]
    remaining: dict[str, Any]


class OrgStats(BaseModel):
    org_id: str
    plan: str
    billing_period: str
    eval_runs_this_period: int
    api_requests_this_period: int


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/usage/current",
    summary="Current billing period usage for the org",
)
async def get_current_usage(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
) -> UsageSummary:
    period = _current_period()
    usage_repo = UsageRepository(db)
    record = await usage_repo.get_or_create(current_org.id, period)
    return UsageSummary(
        billing_period=period,
        eval_runs=record.eval_runs,
        test_cases_executed=record.test_cases_executed,
        judge_calls=record.judge_calls,
        storage_bytes=record.storage_bytes,
        api_requests=record.api_requests,
        llm_tokens_consumed=record.llm_tokens_consumed,
    )


@router.get(
    "/usage/history",
    summary="Monthly usage aggregate history for the org",
)
async def get_usage_history(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
) -> list[UsageSummary]:
    usage_repo = UsageRepository(db)
    records = await usage_repo.list_for_org(current_org.id)
    return [
        UsageSummary(
            billing_period=r.billing_period,
            eval_runs=r.eval_runs,
            test_cases_executed=r.test_cases_executed,
            judge_calls=r.judge_calls,
            storage_bytes=r.storage_bytes,
            api_requests=r.api_requests,
            llm_tokens_consumed=r.llm_tokens_consumed,
        )
        for r in records
    ]


@router.get(
    "/billing",
    summary="Current subscription and plan state",
)
async def get_billing_state(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
) -> BillingState:
    billing_repo = BillingRepository(db)
    sub = await billing_repo.get_or_create(current_org.id)
    return BillingState(
        plan=sub.plan,
        status=sub.status,
        provider=sub.provider,
        current_period_start=(
            sub.current_period_start.isoformat() if sub.current_period_start else None
        ),
        current_period_end=(
            sub.current_period_end.isoformat() if sub.current_period_end else None
        ),
        external_subscription_id=sub.external_subscription_id,
    )


@router.get(
    "/plan-limits",
    summary="Plan limits and remaining quota for current billing period",
)
async def get_plan_limits(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
) -> PlanLimits:
    period = _current_period()
    billing_repo = BillingRepository(db)
    usage_repo = UsageRepository(db)

    plan = await billing_repo.get_plan(current_org.id)
    limits = _PLAN_LIMITS.get(plan, _PLAN_LIMITS["free"])
    usage_record = await usage_repo.get_or_create(current_org.id, period)

    usage_summary = UsageSummary(
        billing_period=period,
        eval_runs=usage_record.eval_runs,
        test_cases_executed=usage_record.test_cases_executed,
        judge_calls=usage_record.judge_calls,
        storage_bytes=usage_record.storage_bytes,
        api_requests=usage_record.api_requests,
        llm_tokens_consumed=usage_record.llm_tokens_consumed,
    )

    remaining = {
        "eval_runs": _remaining(usage_record.eval_runs, limits.get("eval_runs_per_month", 0)),
        "api_requests": _remaining(usage_record.api_requests, limits.get("api_requests_per_month", 0)),
        "judge_calls": _remaining(usage_record.judge_calls, limits.get("judge_calls_per_month", 0)),
    }

    return PlanLimits(
        plan=plan,
        limits=limits,
        remaining=remaining,
        current_usage=usage_summary,
    )


@router.get(
    "/summary",
    summary="Combined usage, billing, and plan-limits summary for admin dashboard",
)
async def get_admin_summary(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("billing:manage")),
    db: AsyncSession = Depends(get_db),
) -> AdminSummary:
    period = _current_period()
    billing_repo = BillingRepository(db)
    usage_repo = UsageRepository(db)

    plan = await billing_repo.get_plan(current_org.id)
    sub = await billing_repo.get_or_create(current_org.id)
    limits = _PLAN_LIMITS.get(plan, _PLAN_LIMITS["free"])
    usage_record = await usage_repo.get_or_create(current_org.id, period)

    usage_summary = UsageSummary(
        billing_period=period,
        eval_runs=usage_record.eval_runs,
        test_cases_executed=usage_record.test_cases_executed,
        judge_calls=usage_record.judge_calls,
        storage_bytes=usage_record.storage_bytes,
        api_requests=usage_record.api_requests,
        llm_tokens_consumed=usage_record.llm_tokens_consumed,
    )

    billing_state = BillingState(
        plan=sub.plan,
        status=sub.status,
        provider=sub.provider,
        current_period_start=(
            sub.current_period_start.isoformat() if sub.current_period_start else None
        ),
        current_period_end=(
            sub.current_period_end.isoformat() if sub.current_period_end else None
        ),
        external_subscription_id=sub.external_subscription_id,
    )

    remaining = {
        "eval_runs": _remaining(usage_record.eval_runs, limits.get("eval_runs_per_month", 0)),
        "api_requests": _remaining(usage_record.api_requests, limits.get("api_requests_per_month", 0)),
        "judge_calls": _remaining(usage_record.judge_calls, limits.get("judge_calls_per_month", 0)),
    }

    return AdminSummary(
        org_id=current_org.id,
        usage=usage_summary,
        billing=billing_state,
        plan_limits=limits,
        remaining=remaining,
    )


@router.get(
    "/org-stats",
    summary="Non-sensitive org statistics (accessible to all members)",
)
async def get_org_stats(
    current_org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> OrgStats:
    """Return lightweight usage stats visible to all org members."""
    period = _current_period()
    billing_repo = BillingRepository(db)
    usage_repo = UsageRepository(db)

    plan = await billing_repo.get_plan(current_org.id)
    usage_record = await usage_repo.get_or_create(current_org.id, period)

    return OrgStats(
        org_id=current_org.id,
        plan=plan,
        billing_period=period,
        eval_runs_this_period=usage_record.eval_runs,
        api_requests_this_period=usage_record.api_requests,
    )
