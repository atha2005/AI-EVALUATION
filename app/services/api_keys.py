"""Scoped API key service with one-time secret materialization.

The service generates raw API key material once at creation time, stores only
the bcrypt hash plus metadata through ``APIKeyRepository``, and provides
verification, revocation, scope normalization, and usage tracking helpers.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from secrets import token_urlsafe
from typing import Any, Iterable

import bcrypt

from app.repositories.api_key_repository import APIKeyRepository

_DEFAULT_KEY_PREFIX = "aiev1"
_DEFAULT_SECRET_BYTES = 32
_LOOKUP_PREFIX_LENGTH = 16

_ACCESS_LEVELS = {
    "read": {"read"},
    "write": {"read", "write"},
    "manage": {"read", "write", "manage"},
    "admin": {"read", "write", "manage", "admin"},
}


@dataclass(slots=True)
class APIKeyMaterial:
    """Returned exactly once when a key is created."""

    key_id: str
    org_id: str
    name: str
    key_prefix: str
    raw_key: str
    scopes: frozenset[str]
    expires_at: datetime | None


@dataclass(slots=True)
class APIKeyVerification:
    """Normalized verification result for a presented API key."""

    key_id: str
    org_id: str
    name: str
    scopes: frozenset[str]
    request_count: int
    last_used_at: datetime | None


def generate_raw_key(*, prefix: str = _DEFAULT_KEY_PREFIX) -> str:
    """Generate a random raw API key string with a stable prefix."""
    secret = token_urlsafe(_DEFAULT_SECRET_BYTES)
    return f"{prefix}.{secret}"


def hash_key(raw_key: str) -> str:
    """Return a bcrypt hash for *raw_key* using a per-key salt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(raw_key.encode("utf-8"), salt).decode("utf-8")


def verify_hash(raw_key: str, key_hash: str) -> bool:
    """Return True when *raw_key* matches *key_hash*."""
    return bcrypt.checkpw(raw_key.encode("utf-8"), key_hash.encode("utf-8"))


def key_lookup_prefix(raw_key: str) -> str:
    """Return the persisted lookup prefix used to narrow verification candidates."""
    return raw_key[:_LOOKUP_PREFIX_LENGTH]


def _normalize_scope_item(scope: str) -> frozenset[str]:
    scope = scope.strip()
    if not scope:
        return frozenset()
    if ":" not in scope:
        return frozenset({f"{scope}:read"})
    resource, level = scope.split(":", 1)
    resource = resource.strip()
    level = level.strip()
    if not resource or not level:
        return frozenset()
    return frozenset({f"{resource}:{item}" for item in _ACCESS_LEVELS.get(level, {level})})


def resolve_scopes(scopes: Any) -> frozenset[str]:
    """Normalize scope declarations into concrete permission strings.

    Supported inputs:
    - ``None`` -> empty set
    - ``str`` -> either ``resource`` or ``resource:level``
    - iterable of strings -> merged normalized permissions
    - mapping of resource -> bool | str | iterable[str]
    """
    resolved: set[str] = set()
    if scopes is None:
        return frozenset()
    if isinstance(scopes, str):
        return _normalize_scope_item(scopes)
    if isinstance(scopes, dict):
        for resource, value in scopes.items():
            resource_name = str(resource).strip()
            if not resource_name:
                continue
            if isinstance(value, bool):
                if value:
                    resolved.add(f"{resource_name}:read")
                continue
            if isinstance(value, str):
                normalized = _normalize_scope_item(
                    value if ":" in value else f"{resource_name}:{value}"
                )
                resolved.update(normalized)
                continue
            if isinstance(value, Iterable):
                for item in value:
                    if item is None:
                        continue
                    normalized = _normalize_scope_item(
                        str(item) if ":" in str(item) else f"{resource_name}:{item}"
                    )
                    resolved.update(normalized)
        return frozenset(resolved)
    if isinstance(scopes, Iterable):
        for item in scopes:
            if item is None:
                continue
            resolved.update(_normalize_scope_item(str(item)))
        return frozenset(resolved)
    return frozenset()


def has_scope(granted: Iterable[str], requested: str) -> bool:
    """Return True if *granted* covers *requested* after scope normalization."""
    requested_scopes = resolve_scopes(requested)
    granted_scopes = frozenset(granted)
    return requested_scopes <= granted_scopes


class APIKeyService:
    """High-level API key lifecycle service."""

    def __init__(self, repository: APIKeyRepository) -> None:
        self._repository = repository
        # Fallback only for mock records that do not expose a persisted counter.
        self._request_counts: dict[str, int] = {}

    def get_request_count(self, key_id: str) -> int:
        """Return the in-memory request count for a verified key."""
        return self._request_counts.get(key_id, 0)

    async def create_key(
        self,
        *,
        org_id: str,
        name: str,
        scopes: Any = None,
        expires_at: datetime | None = None,
        prefix: str = _DEFAULT_KEY_PREFIX,
    ) -> APIKeyMaterial:
        """Create a new API key and return the raw secret once."""
        raw_key = generate_raw_key(prefix=prefix)
        key_hash = hash_key(raw_key)
        normalized_scopes = resolve_scopes(scopes)

        record = await self._repository.create(
            org_id=org_id,
            name=name,
            key_prefix=key_lookup_prefix(raw_key),
            key_hash=key_hash,
            scopes={"permissions": sorted(normalized_scopes)},
            expires_at=expires_at,
        )
        self._request_counts.setdefault(record.id, 0)
        return APIKeyMaterial(
            key_id=record.id,
            org_id=record.org_id,
            name=record.name,
            key_prefix=record.key_prefix,
            raw_key=raw_key,
            scopes=normalized_scopes,
            expires_at=record.expires_at,
        )

    async def verify_key(
        self,
        *,
        org_id: str,
        raw_key: str,
    ) -> APIKeyVerification | None:
        """Verify a presented key for *org_id* and update usage tracking."""
        prefix = key_lookup_prefix(raw_key).strip()
        if not prefix:
            return None

        candidates = await self._repository.find_by_prefix(org_id, prefix)
        for candidate in candidates:
            if not candidate.is_active:
                continue
            if candidate.expires_at is not None and candidate.expires_at <= datetime.now(timezone.utc):
                continue
            if not verify_hash(raw_key, candidate.key_hash):
                continue

            now = datetime.now(timezone.utc)
            await self._repository.touch(candidate.id)
            if hasattr(candidate, "request_count"):
                candidate.request_count = int(getattr(candidate, "request_count", 0) or 0) + 1
                current_count = candidate.request_count
            else:
                self._request_counts[candidate.id] = self._request_counts.get(candidate.id, 0) + 1
                current_count = self._request_counts[candidate.id]
            return APIKeyVerification(
                key_id=candidate.id,
                org_id=candidate.org_id,
                name=candidate.name,
                scopes=resolve_scopes(candidate.scopes),
                request_count=current_count,
                last_used_at=now,
            )
        return None

    async def revoke_key(self, *, org_id: str, key_id: str) -> bool:
        """Revoke a key in an org-scoped way."""
        revoked = await self._repository.revoke(org_id, key_id)
        return revoked is not None

    def resolve_scopes(self, scopes: Any) -> frozenset[str]:
        """Instance-level helper to normalize scopes."""
        return resolve_scopes(scopes)

    def has_scope(self, granted: Iterable[str], requested: str) -> bool:
        """Return True if the granted scopes cover the requested scope."""
        return has_scope(granted, requested)


__all__ = [
    "APIKeyMaterial",
    "APIKeyService",
    "APIKeyVerification",
    "generate_raw_key",
    "hash_key",
    "has_scope",
    "key_lookup_prefix",
    "resolve_scopes",
    "verify_hash",
]
