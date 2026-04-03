"""Repository for BillingSubscription records."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import BillingSubscription
from app.repositories.base import BaseRepository


class BillingRepository(BaseRepository):
    """Operations for billing/subscription state per organization."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_or_create(self, org_id: str) -> BillingSubscription:
        """Fetch the subscription for an org, creating a free-tier one if absent."""
        result = await self._session.execute(
            select(BillingSubscription).where(BillingSubscription.org_id == org_id)
        )
        sub = result.scalar_one_or_none()
        if sub is None:
            sub = BillingSubscription(org_id=org_id)
            self._session.add(sub)
            await self._session.flush()
        return sub

    async def get_plan(self, org_id: str) -> str:
        """Return the current plan identifier for an org (defaults to 'free')."""
        sub = await self.get_or_create(org_id)
        return sub.plan

    async def get_by_external_customer_id(
        self,
        external_customer_id: str,
    ) -> BillingSubscription | None:
        result = await self._session.execute(
            select(BillingSubscription).where(
                BillingSubscription.external_customer_id == external_customer_id
            )
        )
        return result.scalar_one_or_none()

    async def get_by_external_subscription_id(
        self,
        external_subscription_id: str,
    ) -> BillingSubscription | None:
        result = await self._session.execute(
            select(BillingSubscription).where(
                BillingSubscription.external_subscription_id == external_subscription_id
            )
        )
        return result.scalar_one_or_none()

    async def update_plan(
        self,
        org_id: str,
        *,
        plan: str,
        status: str = "active",
        provider: str | None = None,
        external_subscription_id: str | None = None,
        external_customer_id: str | None = None,
        current_period_start: datetime | None = None,
        current_period_end: datetime | None = None,
        plan_limits: dict[str, Any] | None = None,
    ) -> BillingSubscription:
        """Update subscription plan and external provider references."""
        sub = await self.get_or_create(org_id)
        sub.plan = plan
        sub.status = status
        if provider is not None:
            sub.provider = provider
        if external_subscription_id is not None:
            sub.external_subscription_id = external_subscription_id
        if external_customer_id is not None:
            sub.external_customer_id = external_customer_id
        if current_period_start is not None:
            sub.current_period_start = current_period_start
        if current_period_end is not None:
            sub.current_period_end = current_period_end
        if plan_limits is not None:
            sub.plan_limits = plan_limits
        await self._session.flush()
        return sub

    async def cancel(self, org_id: str) -> BillingSubscription:
        sub = await self.get_or_create(org_id)
        sub.status = "cancelled"
        await self._session.flush()
        return sub
