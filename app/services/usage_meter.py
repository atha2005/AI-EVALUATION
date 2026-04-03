"""Plan-aware usage metering and quota enforcement."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from app.repositories.billing_repository import BillingRepository
from app.repositories.usage_repository import UsageRepository

USAGE_FIELDS = (
    "eval_runs",
    "test_cases_executed",
    "judge_calls",
    "storage_bytes",
    "api_requests",
    "llm_tokens_consumed",
)

DEFAULT_PLAN_LIMITS: dict[str, dict[str, int | None]] = {
    "free": {
        "eval_runs": 10,
        "test_cases_executed": 500,
        "judge_calls": 100,
        "storage_bytes": 5_000_000,
        "api_requests": 2_000,
        "llm_tokens_consumed": 500_000,
    },
    "pro": {
        "eval_runs": 250,
        "test_cases_executed": 25_000,
        "judge_calls": 5_000,
        "storage_bytes": 250_000_000,
        "api_requests": 100_000,
        "llm_tokens_consumed": 25_000_000,
    },
    "enterprise": {
        "eval_runs": None,
        "test_cases_executed": None,
        "judge_calls": None,
        "storage_bytes": None,
        "api_requests": None,
        "llm_tokens_consumed": None,
    },
}


@dataclass(slots=True)
class PlanLimitExceededError(RuntimeError):
    plan: str
    metric: str
    limit: int
    used: int
    requested: int
    billing_period: str

    def __str__(self) -> str:
        return (
            f"Plan '{self.plan}' limit exceeded for {self.metric}: "
            f"{self.used}+{self.requested}>{self.limit} in {self.billing_period}."
        )


def current_billing_period(now: datetime | None = None) -> str:
    """Return the UTC billing period as YYYY-MM."""
    instant = now or datetime.now(timezone.utc)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=timezone.utc)
    else:
        instant = instant.astimezone(timezone.utc)
    return instant.strftime("%Y-%m")


class UsageMeterService:
    """Resolve plan limits, enforce quotas, and persist usage deltas."""

    def __init__(
        self,
        usage_repository: UsageRepository,
        billing_repository: BillingRepository,
    ) -> None:
        self._usage_repository = usage_repository
        self._billing_repository = billing_repository

    async def get_usage_record(self, org_id: str, *, billing_period: str | None = None):
        period = billing_period or current_billing_period()
        return await self._usage_repository.get_or_create(org_id, period)

    async def get_plan_limits(self, org_id: str) -> tuple[str, dict[str, int | None]]:
        subscription = await self._billing_repository.get_or_create(org_id)
        limits = dict(DEFAULT_PLAN_LIMITS.get(subscription.plan, DEFAULT_PLAN_LIMITS["free"]))
        overrides = subscription.plan_limits or {}
        for field in USAGE_FIELDS:
            if field not in overrides:
                continue
            value = overrides[field]
            limits[field] = None if value is None else int(value)
        return subscription.plan, limits

    async def ensure_within_plan(
        self,
        org_id: str,
        *,
        billing_period: str | None = None,
        **increments: int,
    ) -> None:
        period = billing_period or current_billing_period()
        record = await self._usage_repository.get_or_create(org_id, period)
        plan, limits = await self.get_plan_limits(org_id)
        for field in USAGE_FIELDS:
            delta = int(increments.get(field, 0) or 0)
            if delta <= 0:
                continue
            limit = limits.get(field)
            if limit is None:
                continue
            used = int(getattr(record, field, 0) or 0)
            if used + delta > limit:
                raise PlanLimitExceededError(
                    plan=plan,
                    metric=field,
                    limit=int(limit),
                    used=used,
                    requested=delta,
                    billing_period=period,
                )

    async def record_usage(
        self,
        org_id: str,
        *,
        billing_period: str | None = None,
        **increments: int,
    ):
        period = billing_period or current_billing_period()
        payload = {
            field: int(increments.get(field, 0) or 0)
            for field in USAGE_FIELDS
        }
        return await self._usage_repository.increment(org_id, period, **payload)
