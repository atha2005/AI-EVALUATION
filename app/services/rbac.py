"""Role-based access control service for tenant-scoped organization access.

The RBAC layer resolves a caller's active organization membership, maps the
membership role to an effective permission set, and exposes helpers that can
be used both inside service code and directly from FastAPI routes.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Callable

from fastapi import Depends, HTTPException

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.auth import ClerkClaims
    from app.models.db_models import Membership, Organization


class Role(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


ROLE_PERMISSIONS: dict[Role, frozenset[str]] = {
    Role.VIEWER: frozenset(
        {
            "run:read",
            "model:read",
            "suite:read",
            "report:read",
        }
    ),
    Role.MEMBER: frozenset(
        {
            "run:create",
            "suite:generate",
        }
    ),
    Role.ADMIN: frozenset(
        {
            "model:register",
            "member:manage",
            "api_key:manage",
            "audit:read",
        }
    ),
    Role.OWNER: frozenset(
        {
            "billing:manage",
            "settings:admin",
        }
    ),
}


def _parents(role: Role) -> tuple[Role, ...]:
    if role is Role.MEMBER:
        return (Role.VIEWER,)
    if role is Role.ADMIN:
        return (Role.MEMBER, Role.VIEWER)
    if role is Role.OWNER:
        return (Role.ADMIN, Role.MEMBER, Role.VIEWER)
    return ()


def _coerce_role(role: str | Role) -> Role | None:
    try:
        return role if isinstance(role, Role) else Role(role)
    except ValueError:
        return None


def _allowed_permissions(role: Role) -> frozenset[str]:
    inherited: set[str] = set()
    for parent in _parents(role):
        inherited.update(ROLE_PERMISSIONS[parent])
    inherited.update(ROLE_PERMISSIONS[role])
    return frozenset(inherited)


PERMISSIONS: dict[str, Role] = {}
for _role in (Role.VIEWER, Role.MEMBER, Role.ADMIN, Role.OWNER):
    for _permission in _allowed_permissions(_role):
        PERMISSIONS[_permission] = _role


def has_permission(role: str | Role, permission: str) -> bool:
    """Return True if *role* satisfies the minimum requirement for *permission*."""
    effective_role = _coerce_role(role)
    if effective_role is None or permission not in PERMISSIONS:
        return False
    return permission in _allowed_permissions(effective_role)


def require_permission(role: str | Role, permission: str) -> Role:
    """Raise HTTPException(403) if *role* lacks *permission*."""
    effective_role = _coerce_role(role)
    if effective_role is None:
        raise HTTPException(status_code=403, detail="Organization membership role is invalid")
    if permission not in PERMISSIONS:
        raise HTTPException(status_code=403, detail=f"Unknown permission '{permission}'")
    if not has_permission(role, permission):
        raise HTTPException(
            status_code=403,
            detail=f"Role '{effective_role.value}' lacks permission '{permission}'",
        )
    return effective_role


async def get_membership(
    user_id: str,
    org_id: str,
    session: "AsyncSession",
) -> "Membership | None":
    """Return the caller's active membership, if one exists for the org."""
    from app.repositories.membership_repository import MembershipRepository

    repo = MembershipRepository(session)
    membership = await repo.get_member(org_id, user_id)
    if membership is None or not membership.is_active:
        return None
    return membership


async def get_user_role(
    user_id: str,
    org_id: str,
    session: "AsyncSession",
) -> Role | None:
    """Return the user's role string in *org_id*, or None if not a member."""
    membership = await get_membership(user_id, org_id, session)
    if membership is None:
        return None
    return _coerce_role(membership.role)


async def require_role(
    user_id: str,
    org_id: str,
    permission: str,
    session: "AsyncSession",
) -> Role:
    """Fetch user role and raise 403 if insufficient.

    Returns the role string on success so callers can use it without a
    second lookup.
    """
    role = await get_user_role(user_id, org_id, session)
    if role is None:
        raise HTTPException(
            status_code=403,
            detail="User is not an active member of this organization",
        )
    return require_permission(role, permission)


def require_org_permission(permission: str) -> Callable[..., Role]:
    """Return a FastAPI dependency enforcing an org-scoped permission."""

    from api.deps import get_current_org, get_current_user
    from app.database import get_db

    async def dependency(
        current_user: "ClerkClaims" = Depends(get_current_user),
        current_org: "Organization" = Depends(get_current_org),
        session: "AsyncSession" = Depends(get_db),
    ) -> Role:
        return await require_role(
            user_id=current_user.user_id,
            org_id=current_org.id,
            permission=permission,
            session=session,
        )

    return dependency


__all__ = [
    "Role",
    "ROLE_PERMISSIONS",
    "PERMISSIONS",
    "get_membership",
    "get_user_role",
    "has_permission",
    "require_permission",
    "require_role",
    "require_org_permission",
]
