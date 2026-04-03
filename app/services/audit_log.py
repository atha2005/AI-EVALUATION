"""High-level audit logging helpers for tenant-scoped operational events."""

from __future__ import annotations

from typing import Any

from app.auth import ClerkClaims
from app.repositories.audit_repository import AuditRepository
from app.services.api_keys import APIKeyMaterial


class AuditLogService:
    """Write normalized audit events through the repository layer."""

    def __init__(self, repository: AuditRepository) -> None:
        self._repository = repository

    async def log_event(
        self,
        *,
        org_id: str,
        action: str,
        target_type: str,
        target_id: str,
        actor: ClerkClaims | None = None,
        action_metadata: dict[str, Any] | None = None,
    ):
        actor_type = "user" if actor is not None else "system"
        actor_id = actor.user_id if actor is not None else None
        actor_email = actor.email if actor is not None else None
        return await self._repository.log(
            org_id=org_id,
            actor_id=actor_id,
            actor_type=actor_type,
            actor_email=actor_email,
            action=action,
            target_type=target_type,
            target_id=target_id,
            action_metadata=action_metadata or {},
        )

    async def log_api_key_created(
        self,
        *,
        org_id: str,
        actor: ClerkClaims,
        material: APIKeyMaterial,
    ):
        return await self.log_event(
            org_id=org_id,
            actor=actor,
            action="api_key.created",
            target_type="api_key",
            target_id=material.key_id,
            action_metadata={
                "name": material.name,
                "key_prefix": material.key_prefix,
                "scopes": sorted(material.scopes),
                "expires_at": material.expires_at.isoformat() if material.expires_at else None,
            },
        )

    async def log_api_key_revoked(
        self,
        *,
        org_id: str,
        actor: ClerkClaims,
        key_id: str,
        key_prefix: str,
        name: str,
    ):
        return await self.log_event(
            org_id=org_id,
            actor=actor,
            action="api_key.revoked",
            target_type="api_key",
            target_id=key_id,
            action_metadata={
                "name": name,
                "key_prefix": key_prefix,
            },
        )

    async def log_api_key_verification_failed(
        self,
        *,
        org_id: str,
        actor: ClerkClaims,
        presented_prefix: str,
        reason: str,
    ):
        return await self.log_event(
            org_id=org_id,
            actor=actor,
            action="api_key.verification_failed",
            target_type="api_key",
            target_id=presented_prefix or "unknown",
            action_metadata={"reason": reason},
        )


__all__ = ["AuditLogService"]
