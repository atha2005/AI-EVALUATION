"""Stripe billing webhook validation and subscription synchronization."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import stripe

from app.repositories.billing_repository import BillingRepository


def _from_unix_timestamp(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    return datetime.fromtimestamp(int(value), tz=timezone.utc)


class StripeBillingService:
    """Validate Stripe webhooks and sync subscription state."""

    def __init__(
        self,
        repository: BillingRepository,
        *,
        webhook_secret: str,
        starter_price_id: str | None = None,
        pro_price_id: str | None = None,
    ) -> None:
        self._repository = repository
        self._webhook_secret = webhook_secret
        self._starter_price_id = starter_price_id
        self._pro_price_id = pro_price_id

    def construct_event(self, payload: bytes, signature: str) -> dict[str, Any]:
        return stripe.Webhook.construct_event(payload, signature, self._webhook_secret)

    async def handle_webhook(self, payload: bytes, signature: str) -> dict[str, Any]:
        event = self.construct_event(payload, signature)
        await self.apply_event(event)
        return event

    async def apply_event(self, event: dict[str, Any]) -> None:
        event_type = str(event.get("type", ""))
        data = event.get("data", {}) or {}
        obj = data.get("object", {}) or {}

        if event_type in {
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
        }:
            await self._sync_subscription(
                obj,
                cancelled=(event_type == "customer.subscription.deleted"),
            )
            return

        if event_type == "invoice.payment_failed":
            await self._mark_payment_failed(obj)

    async def _resolve_org_id(self, payload: dict[str, Any]) -> str:
        metadata = payload.get("metadata", {}) or {}
        if metadata.get("org_id"):
            return str(metadata["org_id"])

        subscription_id = payload.get("subscription") or payload.get("id")
        if subscription_id:
            existing = await self._repository.get_by_external_subscription_id(str(subscription_id))
            if existing is not None:
                return existing.org_id

        customer_id = payload.get("customer")
        if customer_id:
            existing = await self._repository.get_by_external_customer_id(str(customer_id))
            if existing is not None:
                return existing.org_id

        raise ValueError("Unable to resolve organization for Stripe event")

    def _resolve_plan(self, payload: dict[str, Any]) -> str:
        metadata = payload.get("metadata", {}) or {}
        metadata_plan = metadata.get("plan")
        if metadata_plan in {"free", "pro", "enterprise"}:
            return str(metadata_plan)

        price_id = None
        items = payload.get("items", {}) or {}
        item_rows = items.get("data", []) or []
        if item_rows:
            price = item_rows[0].get("price", {}) or {}
            price_id = price.get("id")
        if price_id == self._pro_price_id:
            return "pro"
        if price_id == self._starter_price_id:
            return "free"
        return "free"

    async def _sync_subscription(
        self,
        subscription: dict[str, Any],
        *,
        cancelled: bool,
    ) -> None:
        org_id = await self._resolve_org_id(subscription)
        await self._repository.update_plan(
            org_id,
            plan=self._resolve_plan(subscription),
            status="cancelled" if cancelled else str(subscription.get("status", "active")),
            provider="stripe",
            external_subscription_id=subscription.get("id"),
            external_customer_id=subscription.get("customer"),
            current_period_start=_from_unix_timestamp(subscription.get("current_period_start")),
            current_period_end=_from_unix_timestamp(subscription.get("current_period_end")),
        )

    async def _mark_payment_failed(self, invoice: dict[str, Any]) -> None:
        org_id = await self._resolve_org_id(invoice)
        current = await self._repository.get_or_create(org_id)
        await self._repository.update_plan(
            org_id,
            plan=current.plan,
            status="past_due",
            provider="stripe",
            external_subscription_id=invoice.get("subscription"),
            external_customer_id=invoice.get("customer"),
        )
