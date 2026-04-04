"""Unit tests for api/deps.py FastAPI dependency functions.

Tests are written with asyncio.run() — no pytest-asyncio required.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.auth import AuthError, ClerkClaims
from api.deps import get_current_claims, get_current_org, get_current_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _fake_credentials(token: str = "fake-token") -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


# ---------------------------------------------------------------------------
# get_current_claims tests
# ---------------------------------------------------------------------------


def test_get_current_claims_missing_token():
    """No credentials → 401 with 'Missing authorization token'."""

    async def _run():
        with pytest.raises(HTTPException) as exc_info:
            await get_current_claims(credentials=None)
        assert exc_info.value.status_code == 401
        assert "Missing authorization token" in exc_info.value.detail

    asyncio.run(_run())


def test_get_current_claims_invalid_token():
    """verify_clerk_jwt raising AuthError → 401."""

    async def _run():
        with patch("api.deps.verify_clerk_jwt", new=AsyncMock(side_effect=AuthError("bad"))):
            with pytest.raises(HTTPException) as exc_info:
                await get_current_claims(credentials=_fake_credentials())
            assert exc_info.value.status_code == 401
            assert "bad" in exc_info.value.detail

    asyncio.run(_run())


def test_get_current_claims_valid_token():
    """verify_clerk_jwt returning valid claims → claims object returned."""
    expected = ClerkClaims(user_id="u1", org_id="org_ext_1", email="a@b.com")

    async def _run():
        with patch("api.deps.verify_clerk_jwt", new=AsyncMock(return_value=expected)):
            result = await get_current_claims(credentials=_fake_credentials())
        assert result.user_id == "u1"
        assert result.org_id == "org_ext_1"
        assert result.email == "a@b.com"

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# get_current_org tests
# ---------------------------------------------------------------------------


def test_get_current_org_no_org_id_in_token():
    """Claims with org_id=None → 401 with 'no org_id'."""
    claims = ClerkClaims(user_id="u1", org_id=None, email=None)
    mock_session = MagicMock()

    async def _run():
        with pytest.raises(HTTPException) as exc_info:
            await get_current_org(claims=claims, session=mock_session)
        assert exc_info.value.status_code == 401
        assert "no org_id" in exc_info.value.detail

    asyncio.run(_run())


def test_get_current_org_not_found():
    """OrganizationRepository.get_by_external_id returning None → 404."""
    claims = ClerkClaims(user_id="u1", org_id="ext_1", email=None)
    mock_session = MagicMock()

    async def _run():
        with patch(
            "app.repositories.organization_repository.OrganizationRepository.get_by_external_id",
            new=AsyncMock(return_value=None),
        ):
            with pytest.raises(HTTPException) as exc_info:
                await get_current_org(claims=claims, session=mock_session)
            assert exc_info.value.status_code == 404
            assert "ext_1" in exc_info.value.detail

    asyncio.run(_run())


def test_get_current_org_success():
    """OrganizationRepository.get_by_external_id returning an org → org returned."""
    claims = ClerkClaims(user_id="u1", org_id="ext_1", email="a@b.com")
    mock_session = MagicMock()
    mock_org = MagicMock()
    mock_org.id = "internal-uuid-1"

    async def _run():
        with patch(
            "app.repositories.organization_repository.OrganizationRepository.get_by_external_id",
            new=AsyncMock(return_value=mock_org),
        ):
            result = await get_current_org(claims=claims, session=mock_session)
        assert result is mock_org

    asyncio.run(_run())


# ---------------------------------------------------------------------------
# get_current_user tests
# ---------------------------------------------------------------------------


def test_get_current_user_returns_claims():
    """get_current_user should return the claims unchanged."""
    claims = ClerkClaims(user_id="u2", org_id="org_2", email="x@y.com")

    async def _run():
        result = await get_current_user(claims=claims)
        assert result is claims

    asyncio.run(_run())
