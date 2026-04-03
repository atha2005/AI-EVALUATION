"""Stripe billing webhook endpoints."""

from __future__ import annotations

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request

from app.core.settings import get_settings
from app.database import get_db
from app.repositories.billing_repository import BillingRepository
from app.services.billing import StripeBillingService

router = APIRouter(tags=["billing"])


@router.post("/api/v1/billing/webhook", summary="Process Stripe billing webhooks")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(..., alias="Stripe-Signature"),
    db=Depends(get_db),
) -> dict[str, str]:
    settings = get_settings()
    payload = await request.body()
    service = StripeBillingService(
        BillingRepository(db),
        webhook_secret=settings.stripe.webhook_secret or "",
        starter_price_id=settings.stripe.starter_price_id,
        pro_price_id=settings.stripe.pro_price_id,
    )
    try:
        event = await service.handle_webhook(payload, stripe_signature)
    except (ValueError, stripe.error.SignatureVerificationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"received": "true", "event_type": str(event.get("type", ""))}
