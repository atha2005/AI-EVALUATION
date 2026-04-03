"""API key management endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_org, get_current_user
from app.auth import ClerkClaims
from app.database import get_db
from app.models.db_models import Organization
from app.repositories.api_key_repository import APIKeyRepository
from app.repositories.audit_repository import AuditRepository
from app.services.api_keys import APIKeyService, key_lookup_prefix, resolve_scopes
from app.services.audit_log import AuditLogService
from app.services.rbac import Role, require_org_permission

router = APIRouter(tags=["api_keys"])


class APIKeyCreateRequest(BaseModel):
    name: str
    scopes: dict[str, Any] | list[str] | str | None = Field(default_factory=dict)
    expires_at: datetime | None = None


class APIKeyCreateResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    raw_key: str
    scopes: list[str]
    is_active: bool
    request_count: int
    expires_at: datetime | None


class APIKeyListItem(BaseModel):
    id: str
    name: str
    key_prefix: str
    scopes: list[str]
    is_active: bool
    request_count: int
    last_used_at: datetime | None
    expires_at: datetime | None


class APIKeyVerifyRequest(BaseModel):
    raw_key: str


class APIKeyVerifyResponse(BaseModel):
    valid: bool
    key_id: str | None = None
    name: str | None = None
    scopes: list[str] = Field(default_factory=list)
    request_count: int | None = None
    last_used_at: datetime | None = None


class APIKeyRevokeResponse(BaseModel):
    id: str
    is_active: bool


def _build_services(session: AsyncSession) -> tuple[APIKeyService, AuditLogService]:
    return (
        APIKeyService(APIKeyRepository(session)),
        AuditLogService(AuditRepository(session)),
    )


@router.get("/api/v1/api-keys", response_model=list[APIKeyListItem])
async def list_api_keys(
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("api_key:manage")),
    db: AsyncSession = Depends(get_db),
) -> list[APIKeyListItem]:
    repo = APIKeyRepository(db)
    keys = await repo.list_for_org(current_org.id, active_only=False)
    return [
        APIKeyListItem(
            id=key.id,
            name=key.name,
            key_prefix=key.key_prefix,
            scopes=sorted(resolve_scopes(key.scopes)),
            is_active=key.is_active,
            request_count=getattr(key, "request_count", 0),
            last_used_at=key.last_used_at,
            expires_at=key.expires_at,
        )
        for key in keys
    ]


@router.post(
    "/api/v1/api-keys",
    response_model=APIKeyCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_api_key(
    body: APIKeyCreateRequest,
    current_user: ClerkClaims = Depends(get_current_user),
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("api_key:manage")),
    db: AsyncSession = Depends(get_db),
) -> APIKeyCreateResponse:
    api_keys, audit_logs = _build_services(db)
    material = await api_keys.create_key(
        org_id=current_org.id,
        name=body.name,
        scopes=body.scopes,
        expires_at=body.expires_at,
    )
    await audit_logs.log_api_key_created(
        org_id=current_org.id,
        actor=current_user,
        material=material,
    )
    await db.commit()
    return APIKeyCreateResponse(
        id=material.key_id,
        name=material.name,
        key_prefix=material.key_prefix,
        raw_key=material.raw_key,
        scopes=sorted(material.scopes),
        is_active=True,
        request_count=0,
        expires_at=material.expires_at,
    )


@router.post(
    "/api/v1/api-keys/{key_id}/revoke",
    response_model=APIKeyRevokeResponse,
)
async def revoke_api_key(
    key_id: str,
    current_user: ClerkClaims = Depends(get_current_user),
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("api_key:manage")),
    db: AsyncSession = Depends(get_db),
) -> APIKeyRevokeResponse:
    repo = APIKeyRepository(db)
    audit_logs = AuditLogService(AuditRepository(db))
    existing = await repo.get_by_id(current_org.id, key_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="API key not found")

    revoked = await repo.revoke(current_org.id, key_id)
    if revoked is None:
        raise HTTPException(status_code=404, detail="API key not found")

    await audit_logs.log_api_key_revoked(
        org_id=current_org.id,
        actor=current_user,
        key_id=revoked.id,
        key_prefix=revoked.key_prefix,
        name=revoked.name,
    )
    await db.commit()
    return APIKeyRevokeResponse(id=revoked.id, is_active=revoked.is_active)


@router.post(
    "/api/v1/api-keys/verify",
    response_model=APIKeyVerifyResponse,
)
async def verify_api_key(
    body: APIKeyVerifyRequest,
    current_user: ClerkClaims = Depends(get_current_user),
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("api_key:manage")),
    db: AsyncSession = Depends(get_db),
) -> APIKeyVerifyResponse:
    api_keys, audit_logs = _build_services(db)
    verification = await api_keys.verify_key(
        org_id=current_org.id,
        raw_key=body.raw_key,
    )
    if verification is None:
        await audit_logs.log_api_key_verification_failed(
            org_id=current_org.id,
            actor=current_user,
            presented_prefix=key_lookup_prefix(body.raw_key),
            reason="invalid_or_expired",
        )
        await db.commit()
        return APIKeyVerifyResponse(valid=False)

    await db.commit()
    return APIKeyVerifyResponse(
        valid=True,
        key_id=verification.key_id,
        name=verification.name,
        scopes=sorted(verification.scopes),
        request_count=verification.request_count,
        last_used_at=verification.last_used_at,
    )
