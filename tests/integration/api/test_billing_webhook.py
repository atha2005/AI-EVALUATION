"""P3-034 – integration tests for Stripe webhook billing sync."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient


def _run(coro):
    return asyncio.run(coro)


@asynccontextmanager
async def _test_app():
    from api.main import app
    from app.database import get_db

    session = MagicMock(name="db_session")

    async def _override_db():
        yield session

    app.dependency_overrides[get_db] = _override_db
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def _settings():
    return SimpleNamespace(
        stripe=SimpleNamespace(
            webhook_secret="whsec_test",
            starter_price_id="price_starter",
            pro_price_id="price_pro",
        )
    )


class TestBillingWebhook:
    def test_rejects_invalid_signature(self):
        async def _test():
            with (
                patch("api.routers.billing.get_settings", return_value=_settings()),
                patch(
                    "app.services.billing.stripe.Webhook.construct_event",
                    side_effect=ValueError("bad signature"),
                ),
            ):
                async with _test_app() as client:
                    response = await client.post(
                        "/api/v1/billing/webhook",
                        headers={"Stripe-Signature": "bad"},
                        content=b"{}",
                    )

            assert response.status_code == 400
            assert "bad signature" in response.json()["detail"]

        _run(_test())

    def test_syncs_subscription_created(self):
        async def _test():
            update_plan = AsyncMock()
            event = {
                "type": "customer.subscription.created",
                "data": {
                    "object": {
                        "id": "sub_123",
                        "customer": "cus_123",
                        "status": "active",
                        "current_period_start": 1712100000,
                        "current_period_end": 1714692000,
                        "metadata": {"org_id": "org_123"},
                        "items": {"data": [{"price": {"id": "price_pro"}}]},
                    }
                },
            }
            with (
                patch("api.routers.billing.get_settings", return_value=_settings()),
                patch(
                    "app.services.billing.stripe.Webhook.construct_event",
                    return_value=event,
                ),
                patch(
                    "app.repositories.billing_repository.BillingRepository.update_plan",
                    new=update_plan,
                ),
            ):
                async with _test_app() as client:
                    response = await client.post(
                        "/api/v1/billing/webhook",
                        headers={"Stripe-Signature": "sig"},
                        content=b"{}",
                    )

            assert response.status_code == 200
            args = update_plan.await_args.args
            kwargs = update_plan.await_args.kwargs
            assert args[0] == "org_123"
            assert kwargs["plan"] == "pro"
            assert kwargs["status"] == "active"
            assert kwargs["provider"] == "stripe"

        _run(_test())

    def test_syncs_subscription_deleted(self):
        async def _test():
            update_plan = AsyncMock()
            event = {
                "type": "customer.subscription.deleted",
                "data": {
                    "object": {
                        "id": "sub_cancel",
                        "customer": "cus_cancel",
                        "status": "canceled",
                        "metadata": {"org_id": "org_cancel"},
                        "items": {"data": [{"price": {"id": "price_pro"}}]},
                    }
                },
            }
            with (
                patch("api.routers.billing.get_settings", return_value=_settings()),
                patch(
                    "app.services.billing.stripe.Webhook.construct_event",
                    return_value=event,
                ),
                patch(
                    "app.repositories.billing_repository.BillingRepository.update_plan",
                    new=update_plan,
                ),
            ):
                async with _test_app() as client:
                    response = await client.post(
                        "/api/v1/billing/webhook",
                        headers={"Stripe-Signature": "sig"},
                        content=b"{}",
                    )

            assert response.status_code == 200
            assert update_plan.await_args.kwargs["status"] == "cancelled"

        _run(_test())

    def test_syncs_invoice_payment_failed(self):
        async def _test():
            get_or_create = AsyncMock(
                return_value=SimpleNamespace(plan="pro", org_id="org_existing")
            )
            get_by_external_subscription_id = AsyncMock(
                return_value=SimpleNamespace(org_id="org_existing")
            )
            update_plan = AsyncMock()
            event = {
                "type": "invoice.payment_failed",
                "data": {
                    "object": {
                        "id": "in_123",
                        "subscription": "sub_existing",
                        "customer": "cus_existing",
                        "metadata": {},
                    }
                },
            }
            with (
                patch("api.routers.billing.get_settings", return_value=_settings()),
                patch(
                    "app.services.billing.stripe.Webhook.construct_event",
                    return_value=event,
                ),
                patch(
                    "app.repositories.billing_repository.BillingRepository.get_or_create",
                    new=get_or_create,
                ),
                patch(
                    "app.repositories.billing_repository.BillingRepository.get_by_external_subscription_id",
                    new=get_by_external_subscription_id,
                ),
                patch(
                    "app.repositories.billing_repository.BillingRepository.update_plan",
                    new=update_plan,
                ),
            ):
                async with _test_app() as client:
                    response = await client.post(
                        "/api/v1/billing/webhook",
                        headers={"Stripe-Signature": "sig"},
                        content=b"{}",
                    )

            assert response.status_code == 200
            args = update_plan.await_args.args
            kwargs = update_plan.await_args.kwargs
            assert args[0] == "org_existing"
            assert kwargs["status"] == "past_due"
            assert kwargs["plan"] == "pro"

        _run(_test())
