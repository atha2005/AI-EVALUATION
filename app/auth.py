"""
Clerk JWT verification with JWKS caching.

Public interface:
  - verify_clerk_jwt(token: str) -> ClerkClaims
  - AuthError (exception)
  - ClerkClaims (dataclass)
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass

import httpx
from jose import JWTError, jwt
from jose.exceptions import ExpiredSignatureError, JWTClaimsError

from app.core.settings import get_settings

logger = logging.getLogger(__name__)

_JWKS_CACHE_KEY = "clerk:jwks"
_JWKS_TTL_SECONDS = 86400  # 24 hours


class AuthError(Exception):
    """Raised when JWT verification fails."""


@dataclass
class ClerkClaims:
    """Normalized claims extracted from a verified Clerk JWT."""

    user_id: str
    org_id: str | None
    email: str | None


# ---------------------------------------------------------------------------
# Redis helpers
# ---------------------------------------------------------------------------


async def _get_redis_client():
    """Return a Redis async client or None if Redis is unavailable."""
    settings = get_settings()
    if not settings.redis.enabled or not settings.redis.url:
        return None
    try:
        import redis.asyncio as aioredis  # type: ignore[import]

        client = aioredis.from_url(settings.redis.url, decode_responses=True)
        return client
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to create Redis client: %s", exc)
        return None


async def _cache_get(key: str) -> str | None:
    """Attempt to GET a value from Redis. Returns None on any failure."""
    client = await _get_redis_client()
    if client is None:
        return None
    try:
        value = await client.get(key)
        await client.aclose()
        return value
    except Exception as exc:
        logger.debug("Redis GET failed for key %r: %s", key, exc)
        try:
            await client.aclose()
        except Exception:
            pass
        return None


async def _cache_set(key: str, value: str, ttl: int) -> None:
    """Attempt to SET a value in Redis with TTL. Silently ignores failures."""
    client = await _get_redis_client()
    if client is None:
        return
    try:
        await client.set(key, value, ex=ttl)
        await client.aclose()
    except Exception as exc:
        logger.debug("Redis SET failed for key %r: %s", key, exc)
        try:
            await client.aclose()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# JWKS fetching
# ---------------------------------------------------------------------------


async def _fetch_jwks_from_http(jwks_url: str) -> dict:
    """Fetch JWKS from the Clerk endpoint and return the parsed JSON."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(jwks_url)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as exc:
        raise AuthError(f"Failed to fetch JWKS: {exc}") from exc
    except Exception as exc:
        raise AuthError(f"Failed to fetch JWKS: {exc}") from exc


async def _get_jwks(jwks_url: str, bypass_cache: bool = False) -> dict:
    """Return JWKS, using Redis cache when available."""
    if not bypass_cache:
        try:
            cached = await _cache_get(_JWKS_CACHE_KEY)
        except Exception as exc:
            logger.debug("Redis cache lookup failed; falling back to HTTP: %s", exc)
            cached = None
        if cached is not None:
            try:
                return json.loads(cached)
            except json.JSONDecodeError:
                logger.warning("Corrupted JWKS cache entry; re-fetching from HTTP.")

    jwks = await _fetch_jwks_from_http(jwks_url)
    serialized = json.dumps(jwks)
    await _cache_set(_JWKS_CACHE_KEY, serialized, _JWKS_TTL_SECONDS)
    return jwks


# ---------------------------------------------------------------------------
# Key lookup
# ---------------------------------------------------------------------------


def _find_key(jwks: dict, kid: str) -> dict | None:
    """Return the JWK matching the given key ID, or None."""
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            return key
    return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def verify_clerk_jwt(token: str) -> ClerkClaims:
    """
    Verify a Clerk JWT token and return normalized claims.

    Steps:
    1. Raise AuthError if Clerk is disabled.
    2. Decode the token header to get the 'kid'.
    3. Fetch JWKS from Redis cache, then HTTP on miss.
    4. Find the matching key by 'kid'; re-fetch from HTTP if not found (stale cache).
    5. Verify the JWT signature and claims with python-jose.
    6. Return ClerkClaims(user_id, org_id, email).

    Raises:
        AuthError: for any verification or configuration failure.
    """
    settings = get_settings()

    if not settings.clerk.enabled:
        raise AuthError("Clerk authentication not enabled")

    if not settings.clerk.frontend_api_url:
        raise AuthError("CLERK_FRONTEND_API_URL is not configured")

    jwks_url = f"{settings.clerk.frontend_api_url.rstrip('/')}/.well-known/jwks.json"

    # Decode the header without verification to extract kid.
    try:
        header = jwt.get_unverified_header(token)
    except JWTError as exc:
        raise AuthError(f"Invalid token header: {exc}") from exc

    kid = header.get("kid")
    if not kid:
        raise AuthError("Token header is missing 'kid'")

    # Try cache-backed JWKS first.
    jwks = await _get_jwks(jwks_url, bypass_cache=False)
    key = _find_key(jwks, kid)

    # On cache miss for the kid, try a fresh HTTP fetch once.
    if key is None:
        logger.debug("kid %r not found in cached JWKS; re-fetching from HTTP", kid)
        jwks = await _get_jwks(jwks_url, bypass_cache=True)
        key = _find_key(jwks, kid)

    if key is None:
        raise AuthError(f"No JWKS key found for kid='{kid}'")

    # Determine algorithm; default to RS256.
    algorithm = key.get("alg", "RS256")
    algorithms = [algorithm] if algorithm else ["RS256"]

    # Verify and decode the JWT.
    try:
        payload = jwt.decode(
            token,
            key,
            algorithms=algorithms,
            audience=settings.clerk.jwt_audience,
        )
    except ExpiredSignatureError as exc:
        raise AuthError(f"Token has expired: {exc}") from exc
    except JWTClaimsError as exc:
        raise AuthError(f"Token claims invalid: {exc}") from exc
    except JWTError as exc:
        raise AuthError(f"Token verification failed: {exc}") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise AuthError("Token payload is missing 'sub' claim")

    return ClerkClaims(
        user_id=user_id,
        org_id=payload.get("org_id"),
        email=payload.get("email"),
    )
