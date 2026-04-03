"""FastAPI dependency functions for authentication and tenant resolution.

Public API:
  - get_current_claims  – extract and verify Clerk JWT; returns ClerkClaims
  - get_current_user    – alias that returns the verified ClerkClaims
  - get_current_org     – resolve the Organization for the authenticated user's org claim
  - get_api_key_context – verify a machine API key and apply plan rate limits
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth import AuthError, ClerkClaims, verify_clerk_jwt
from app.database import get_db
from app.models.db_models import Organization
from app.repositories.api_key_repository import APIKeyRepository
from app.repositories.billing_repository import BillingRepository
from app.repositories.usage_repository import UsageRepository
from app.services.api_keys import APIKeyService
from app.services.rate_limit import RateLimitResult, TokenBucketRateLimiter
from app.services.usage_meter import PlanLimitExceededError, UsageMeterService

_bearer = HTTPBearer(auto_error=False)
_api_key_bearer = HTTPBearer(auto_error=False, scheme_name="ApiKeyBearer")


@dataclass(slots=True)
class MachineAPIContext:
    org_id: str
    api_key_id: str
    api_key_name: str
    scopes: frozenset[str]
    plan: str
    rate_limit: RateLimitResult


async def get_current_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> ClerkClaims:
    """Extract and verify Clerk JWT from Authorization: Bearer header."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing authorization token")
    try:
        return await verify_clerk_jwt(credentials.credentials)
    except AuthError as e:
        raise HTTPException(status_code=401, detail=str(e))


async def get_current_org(
    claims: ClerkClaims = Depends(get_current_claims),
    session=Depends(get_db),  # AsyncSession from app.database
) -> Organization:
    """Resolve the Organization for the authenticated user's org claim.

    Uses claims.org_id (external Clerk org id) to look up Organization.
    Raises 401 if no org_id in token, 404 if org not found in DB.
    Never trusts org_id from request body.
    """
    if not claims.org_id:
        raise HTTPException(status_code=401, detail="Token contains no org_id claim")
    from app.repositories.organization_repository import OrganizationRepository

    org = await OrganizationRepository(session).get_by_external_id(claims.org_id)
    if org is None:
        raise HTTPException(
            status_code=404,
            detail=f"Organization not found for org_id={claims.org_id!r}",
        )
    return org


async def get_current_user(
    claims: ClerkClaims = Depends(get_current_claims),
) -> ClerkClaims:
    """Return the verified claims for the current user."""
    return claims


async def get_api_key_context(
    org_id_hint: str = Header(..., alias="X-Org-Id"),
    credentials: HTTPAuthorizationCredentials | None = Depends(_api_key_bearer),
    session=Depends(get_db),
) -> MachineAPIContext:
    """Verify a machine API key and enforce the plan's rate limit bucket."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="Missing API key")

    api_keys = APIKeyService(APIKeyRepository(session))
    usage_meter = UsageMeterService(
        UsageRepository(session),
        BillingRepository(session),
    )
    verification = await api_keys.verify_key(
        org_id=org_id_hint,
        raw_key=credentials.credentials,
    )
    if verification is None:
        raise HTTPException(status_code=401, detail="Invalid or expired API key")

    plan = await BillingRepository(session).get_plan(org_id_hint)
    rate_limit = await TokenBucketRateLimiter().consume(
        api_key_id=verification.key_id,
        plan=plan,
    )
    if not rate_limit.allowed:
        retry_after = math.ceil(rate_limit.retry_after_seconds or 0.0)
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded for plan '{plan}'. Retry in {retry_after}s.",
            headers={"Retry-After": str(retry_after)},
        )

    try:
        await usage_meter.ensure_within_plan(org_id_hint, api_requests=1)
    except PlanLimitExceededError as exc:
        raise HTTPException(status_code=402, detail=str(exc))

    await usage_meter.record_usage(org_id_hint, api_requests=1)
    await api_keys.record_request(verification.key_id)

    return MachineAPIContext(
        org_id=org_id_hint,
        api_key_id=verification.key_id,
        api_key_name=verification.name,
        scopes=verification.scopes,
        plan=plan,
        rate_limit=rate_limit,
    )
