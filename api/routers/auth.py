"""P3-026: Organization sync endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.db_models import Membership
from app.repositories.membership_repository import MembershipRepository
from app.repositories.organization_repository import OrganizationRepository
from api.deps import get_current_claims
from app.auth import ClerkClaims

router = APIRouter(tags=["auth"])


class OrgSyncRequest(BaseModel):
    external_org_id: str  # Clerk org id (e.g. "org_abc123")
    name: str
    slug: str | None = None


class OrgSyncResponse(BaseModel):
    id: str
    external_org_id: str | None
    name: str
    slug: str | None
    created: bool  # True if newly created, False if updated


@router.post("/api/v1/auth/sync", response_model=OrgSyncResponse)
async def sync_organization(
    body: OrgSyncRequest,
    claims: ClerkClaims = Depends(get_current_claims),
    session: AsyncSession = Depends(get_db),
) -> OrgSyncResponse:
    """Bootstrap or update an organization row from Clerk org metadata.

    Idempotent: repeated calls with same external_org_id just update name/slug.
    Does NOT require the org to exist already (that's the point — first login creates it).
    """
    if claims.org_id and body.external_org_id != claims.org_id:
        raise HTTPException(
            status_code=403,
            detail="Request org does not match the authenticated Clerk organization",
        )

    repo = OrganizationRepository(session)
    membership_repo = MembershipRepository(session)
    org = await repo.get_by_external_id(body.external_org_id)
    created = False
    if org is None:
        org = await repo.create(
            name=body.name,
            external_org_id=body.external_org_id,
            slug=body.slug,
        )
        created = True
    else:
        await repo.update(org.id, name=body.name, slug=body.slug)
        org = await repo.get_by_id(org.id)  # refresh

    membership = await membership_repo.get_member(org.id, claims.user_id)
    if membership is None:
        await membership_repo.add_member(
            org_id=org.id,
            user_id=claims.user_id,
            role="owner" if created else "member",
        )
    elif not membership.is_active:
        membership.is_active = True

    await session.commit()
    return OrgSyncResponse(
        id=str(org.id),
        external_org_id=org.external_org_id,
        name=org.name,
        slug=org.slug,
        created=created,
    )
