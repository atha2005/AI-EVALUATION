"""
Unit tests for app.auth.verify_clerk_jwt and ClerkClaims.

All tests use unittest.mock – no live Clerk or Redis connections required.
Async tests are run via asyncio.run().
"""
from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from jose.exceptions import JWTError

from app.auth import AuthError, ClerkClaims, verify_clerk_jwt


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_FAKE_TOKEN = "header.payload.signature"

_FAKE_JWKS = {
    "keys": [
        {
            "kty": "RSA",
            "kid": "test-kid-1",
            "alg": "RS256",
            "n": "samplemodulus",
            "e": "AQAB",
        }
    ]
}

_VALID_CLAIMS = {
    "sub": "user_123",
    "org_id": "org_abc",
    "email": "test@example.com",
}


def _make_clerk_settings(enabled: bool = True) -> MagicMock:
    """Return a mock ClerkSettings."""
    clerk = MagicMock()
    clerk.enabled = enabled
    clerk.frontend_api_url = "https://happy-lion-42.clerk.accounts.dev"
    clerk.jwt_audience = "phase3-dashboard"
    return clerk


def _make_settings(clerk_enabled: bool = True, redis_enabled: bool = False) -> MagicMock:
    """Return a mock Settings object."""
    settings = MagicMock()
    settings.clerk = _make_clerk_settings(enabled=clerk_enabled)
    settings.redis = MagicMock()
    settings.redis.enabled = redis_enabled
    settings.redis.url = "redis://localhost:6379/0" if redis_enabled else None
    return settings


# ---------------------------------------------------------------------------
# Test: Clerk disabled raises AuthError
# ---------------------------------------------------------------------------


def test_clerk_disabled_raises_auth_error():
    """When clerk.enabled is False, verify_clerk_jwt must raise AuthError."""
    mock_settings = _make_settings(clerk_enabled=False)

    with patch("app.auth.get_settings", return_value=mock_settings):
        with pytest.raises(AuthError, match="Clerk authentication not enabled"):
            asyncio.run(verify_clerk_jwt(_FAKE_TOKEN))


# ---------------------------------------------------------------------------
# Test: Valid token returns ClerkClaims
# ---------------------------------------------------------------------------


def test_valid_token_returns_claims():
    """Valid token with Redis miss should call HTTP fetch and return ClerkClaims."""
    mock_settings = _make_settings(clerk_enabled=True, redis_enabled=False)

    with patch("app.auth.get_settings", return_value=mock_settings), \
         patch("app.auth.jwt.get_unverified_header", return_value={"kid": "test-kid-1"}), \
         patch("app.auth._cache_get", new_callable=AsyncMock, return_value=None), \
         patch("app.auth._cache_set", new_callable=AsyncMock), \
         patch(
             "app.auth._fetch_jwks_from_http",
             new_callable=AsyncMock,
             return_value=_FAKE_JWKS,
         ), \
         patch("app.auth.jwt.decode", return_value=_VALID_CLAIMS):

        result = asyncio.run(verify_clerk_jwt(_FAKE_TOKEN))

    assert isinstance(result, ClerkClaims)
    assert result.user_id == "user_123"
    assert result.org_id == "org_abc"
    assert result.email == "test@example.com"


# ---------------------------------------------------------------------------
# Test: Invalid signature raises AuthError
# ---------------------------------------------------------------------------


def test_invalid_signature_raises_auth_error():
    """When jose.jwt.decode raises JWTError, verify_clerk_jwt must raise AuthError."""
    mock_settings = _make_settings(clerk_enabled=True, redis_enabled=False)

    with patch("app.auth.get_settings", return_value=mock_settings), \
         patch("app.auth.jwt.get_unverified_header", return_value={"kid": "test-kid-1"}), \
         patch("app.auth._cache_get", new_callable=AsyncMock, return_value=None), \
         patch("app.auth._cache_set", new_callable=AsyncMock), \
         patch(
             "app.auth._fetch_jwks_from_http",
             new_callable=AsyncMock,
             return_value=_FAKE_JWKS,
         ), \
         patch("app.auth.jwt.decode", side_effect=JWTError("bad signature")):

        with pytest.raises(AuthError, match="Token verification failed"):
            asyncio.run(verify_clerk_jwt(_FAKE_TOKEN))


# ---------------------------------------------------------------------------
# Test: Redis cache hit skips HTTP fetch
# ---------------------------------------------------------------------------


def test_redis_cache_hit_skips_http():
    """When Redis returns a cached JWKS, _fetch_jwks_from_http must NOT be called."""
    mock_settings = _make_settings(clerk_enabled=True, redis_enabled=True)
    cached_jwks_json = json.dumps(_FAKE_JWKS)

    with patch("app.auth.get_settings", return_value=mock_settings), \
         patch("app.auth.jwt.get_unverified_header", return_value={"kid": "test-kid-1"}), \
         patch("app.auth._cache_get", new_callable=AsyncMock, return_value=cached_jwks_json), \
         patch("app.auth._cache_set", new_callable=AsyncMock), \
         patch(
             "app.auth._fetch_jwks_from_http",
             new_callable=AsyncMock,
         ) as mock_http, \
         patch("app.auth.jwt.decode", return_value=_VALID_CLAIMS):

        result = asyncio.run(verify_clerk_jwt(_FAKE_TOKEN))

    mock_http.assert_not_called()
    assert result.user_id == "user_123"


# ---------------------------------------------------------------------------
# Test: Redis unavailable falls back to HTTP
# ---------------------------------------------------------------------------


def test_redis_unavailable_falls_back_to_http():
    """When Redis raises an exception, verify_clerk_jwt must fall back to HTTP."""
    mock_settings = _make_settings(clerk_enabled=True, redis_enabled=True)

    async def _failing_cache_get(key: str):
        raise ConnectionError("Redis is down")

    with patch("app.auth.get_settings", return_value=mock_settings), \
         patch("app.auth.jwt.get_unverified_header", return_value={"kid": "test-kid-1"}), \
         patch("app.auth._cache_get", side_effect=_failing_cache_get), \
         patch("app.auth._cache_set", new_callable=AsyncMock), \
         patch(
             "app.auth._fetch_jwks_from_http",
             new_callable=AsyncMock,
             return_value=_FAKE_JWKS,
         ) as mock_http, \
         patch("app.auth.jwt.decode", return_value=_VALID_CLAIMS):

        result = asyncio.run(verify_clerk_jwt(_FAKE_TOKEN))

    mock_http.assert_called_once()
    assert result.user_id == "user_123"
