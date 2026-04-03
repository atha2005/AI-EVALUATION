"""P3-028 – unit tests for the organization RBAC service."""

from __future__ import annotations

import asyncio
from unittest.mock import ANY, AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.auth import ClerkClaims
from app.services.rbac import (
    Role,
    get_membership,
    get_user_role,
    has_permission,
    require_org_permission,
    require_permission,
    require_role,
)


def test_has_permission_honors_role_hierarchy():
    assert has_permission(Role.OWNER, "billing:manage") is True
    assert has_permission(Role.ADMIN, "api_key:manage") is True
    assert has_permission(Role.MEMBER, "run:read") is True
    assert has_permission(Role.VIEWER, "run:create") is False


def test_has_permission_rejects_unknown_inputs():
    assert has_permission("bogus", "run:read") is False
    assert has_permission(Role.ADMIN, "missing:permission") is False


def test_require_permission_returns_normalized_role():
    assert require_permission("admin", "model:register") is Role.ADMIN


def test_require_permission_rejects_unknown_permission():
    with pytest.raises(HTTPException) as exc_info:
        require_permission(Role.ADMIN, "missing:permission")
    assert exc_info.value.status_code == 403
    assert "Unknown permission" in exc_info.value.detail


def test_require_permission_rejects_insufficient_role():
    with pytest.raises(HTTPException) as exc_info:
        require_permission(Role.VIEWER, "suite:generate")
    assert exc_info.value.status_code == 403
    assert "viewer" in exc_info.value.detail


def test_require_permission_rejects_invalid_role():
    with pytest.raises(HTTPException) as exc_info:
        require_permission("bogus", "run:read")
    assert exc_info.value.status_code == 403
    assert "invalid" in exc_info.value.detail.lower()


def test_get_membership_returns_none_for_inactive_membership():
    membership = MagicMock()
    membership.is_active = False

    async def _run():
        with patch(
            "app.repositories.membership_repository.MembershipRepository.get_member",
            new=AsyncMock(return_value=membership),
        ):
            result = await get_membership("user_1", "org_1", MagicMock())
        assert result is None

    asyncio.run(_run())


def test_get_user_role_returns_normalized_role():
    membership = MagicMock()
    membership.role = "owner"
    membership.is_active = True

    async def _run():
        with patch(
            "app.repositories.membership_repository.MembershipRepository.get_member",
            new=AsyncMock(return_value=membership),
        ):
            result = await get_user_role("user_1", "org_1", MagicMock())
        assert result is Role.OWNER

    asyncio.run(_run())


def test_get_user_role_returns_none_for_invalid_membership_role():
    membership = MagicMock()
    membership.role = "superuser"
    membership.is_active = True

    async def _run():
        with patch(
            "app.repositories.membership_repository.MembershipRepository.get_member",
            new=AsyncMock(return_value=membership),
        ):
            result = await get_user_role("user_1", "org_1", MagicMock())
        assert result is None

    asyncio.run(_run())


def test_require_role_checks_membership_backed_permissions():
    membership = MagicMock()
    membership.role = "member"
    membership.is_active = True

    async def _run():
        with patch(
            "app.repositories.membership_repository.MembershipRepository.get_member",
            new=AsyncMock(return_value=membership),
        ):
            result = await require_role("user_1", "org_1", "run:create", MagicMock())
        assert result is Role.MEMBER

    asyncio.run(_run())


def test_require_role_rejects_non_members():
    async def _run():
        with patch(
            "app.repositories.membership_repository.MembershipRepository.get_member",
            new=AsyncMock(return_value=None),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await require_role("user_1", "org_1", "run:create", MagicMock())
            assert exc_info.value.status_code == 403
            assert "active member" in exc_info.value.detail

    asyncio.run(_run())


def test_require_org_permission_dependency_uses_current_context():
    claims = ClerkClaims(user_id="user_1", org_id="org_ext_1", email="user@example.com")
    org = MagicMock()
    org.id = "org_internal_1"
    dependency = require_org_permission("api_key:manage")

    async def _run():
        with patch(
            "app.services.rbac.require_role",
            new=AsyncMock(return_value=Role.ADMIN),
        ) as require_role_mock:
            result = await dependency(
                current_user=claims,
                current_org=org,
                session=MagicMock(),
            )
        assert result is Role.ADMIN
        require_role_mock.assert_awaited_once_with(
            user_id="user_1",
            org_id="org_internal_1",
            permission="api_key:manage",
            session=ANY,
        )

    asyncio.run(_run())
