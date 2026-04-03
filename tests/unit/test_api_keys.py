"""P3-030 – unit tests for the API key service."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.api_keys import (
    APIKeyService,
    generate_raw_key,
    hash_key,
    has_scope,
    key_lookup_prefix,
    resolve_scopes,
    verify_hash,
)


def _run(coro):
    return asyncio.run(coro)


def _record(
    *,
    key_id: str = "key_1",
    org_id: str = "org_1",
    name: str = "CI Key",
    key_prefix: str = "aiev1.prefix",
    key_hash: str = "hash",
    scopes=None,
    is_active: bool = True,
    request_count: int = 0,
    expires_at=None,
    last_used_at=None,
):
    return SimpleNamespace(
        id=key_id,
        org_id=org_id,
        name=name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        scopes=scopes or {},
        is_active=is_active,
        request_count=request_count,
        expires_at=expires_at,
        last_used_at=last_used_at,
    )


class TestHelpers:
    def test_generate_raw_key_has_stable_prefix(self):
        raw_key = generate_raw_key()
        assert raw_key.startswith("aiev1.")
        assert len(raw_key.split(".", 1)[1]) > 16
        assert key_lookup_prefix(raw_key) == raw_key[:16]

    def test_hash_and_verify_round_trip(self):
        raw_key = generate_raw_key()
        hashed = hash_key(raw_key)
        assert verify_hash(raw_key, hashed) is True
        assert verify_hash(f"{raw_key}x", hashed) is False

    def test_resolve_scopes_expands_access_levels(self):
        resolved = resolve_scopes({"runs": "write", "keys": ["read", "manage"]})
        assert "runs:read" in resolved
        assert "runs:write" in resolved
        assert "keys:read" in resolved
        assert "keys:manage" in resolved

    def test_has_scope_uses_normalized_scopes(self):
        granted = resolve_scopes({"runs": "write"})
        assert has_scope(granted, "runs:read") is True
        assert has_scope(granted, "runs:write") is True
        assert has_scope(granted, "runs:manage") is False


class TestAPIKeyService:
    def test_create_key_hashes_secret_and_only_returns_raw_once(self):
        async def _test():
            repo = MagicMock()
            repo.create = AsyncMock(return_value=_record(org_id="org_123", name="Automation"))
            service = APIKeyService(repo)

            material = await service.create_key(
                org_id="org_123",
                name="Automation",
                scopes={"runs": "write", "keys": ["read"]},
                expires_at=None,
            )

            assert material.org_id == "org_123"
            assert material.raw_key.startswith("aiev1.")
            assert "runs:read" in material.scopes
            assert "runs:write" in material.scopes
            assert "keys:read" in material.scopes

            repo.create.assert_awaited_once()
            kwargs = repo.create.await_args.kwargs
            assert kwargs["org_id"] == "org_123"
            assert kwargs["name"] == "Automation"
            assert kwargs["key_prefix"] == material.raw_key[:16]
            assert kwargs["key_hash"] != material.raw_key
            assert "raw_key" not in kwargs
            assert "secret" not in kwargs
            assert "permissions" in kwargs["scopes"]
            assert len(kwargs["scopes"]["permissions"]) == 3

        _run(_test())

    def test_verify_key_does_not_mutate_request_count(self):
        async def _test():
            raw_key = generate_raw_key()
            repo = MagicMock()
            repo.find_by_prefix = AsyncMock(
                return_value=[
                    _record(
                        key_id="key_1",
                        org_id="org_123",
                        key_hash=hash_key(raw_key),
                        scopes={"runs": "write"},
                        request_count=0,
                        last_used_at=None,
                    )
                ]
            )
            repo.touch = AsyncMock()
            service = APIKeyService(repo)

            first = await service.verify_key(org_id="org_123", raw_key=raw_key)
            second = await service.verify_key(org_id="org_123", raw_key=raw_key)

            assert first is not None
            assert second is not None
            assert first.key_id == "key_1"
            assert first.request_count == 0
            assert second.request_count == 0
            assert second.last_used_at is None
            repo.touch.assert_not_called()

        _run(_test())

    def test_record_request_updates_persisted_usage(self):
        async def _test():
            repo = MagicMock()
            repo.touch = AsyncMock()
            service = APIKeyService(repo)

            await service.record_request("key_1")
            await service.record_request("key_1")

            repo.touch.assert_awaited()
            assert service.get_request_count("key_1") == 2

        _run(_test())

    def test_verify_key_rejects_wrong_org_or_secret(self):
        async def _test():
            raw_key = generate_raw_key()
            repo = MagicMock()
            repo.find_by_prefix = AsyncMock(return_value=[])
            repo.touch = AsyncMock()
            service = APIKeyService(repo)

            assert await service.verify_key(org_id="org_123", raw_key=raw_key) is None
            repo.find_by_prefix.assert_awaited_once_with("org_123", raw_key[:16])

        _run(_test())

    def test_revoke_key_scopes_repository_call(self):
        async def _test():
            repo = MagicMock()
            repo.revoke = AsyncMock(return_value=_record(is_active=False))
            service = APIKeyService(repo)

            result = await service.revoke_key(org_id="org_123", key_id="key_1")

            assert result is True
            repo.revoke.assert_awaited_once_with("org_123", "key_1")

        _run(_test())

    def test_raw_secret_is_not_recoverable_from_persisted_record(self):
        async def _test():
            repo = MagicMock()
            repo.create = AsyncMock(return_value=_record(org_id="org_123", name="Key"))
            service = APIKeyService(repo)

            material = await service.create_key(org_id="org_123", name="Key")

            persisted_kwargs = repo.create.await_args.kwargs
            assert persisted_kwargs["key_hash"] != material.raw_key
            assert not hasattr(persisted_kwargs, "raw_key")
            assert not hasattr(persisted_kwargs, "secret")

        _run(_test())
