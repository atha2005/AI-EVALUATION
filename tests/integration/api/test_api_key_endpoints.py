"""P3-031 – integration tests for API key management endpoints."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


def _run(coro):
    return asyncio.run(coro)


@asynccontextmanager
async def _test_app(*, org_id: str = "org_test", user_id: str = "user_1"):
    from api.main import app
    from api.deps import get_current_org, get_current_user
    from app.database import get_db

    session = MagicMock(name="db_session")
    session.commit = AsyncMock()

    async def _override_db():
        yield session

    async def _override_current_org():
        return SimpleNamespace(id=org_id)

    async def _override_current_user():
        return ClerkClaims(user_id=user_id, org_id="org_external", email="user@test.dev")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_org] = _override_current_org
    app.dependency_overrides[get_current_user] = _override_current_user
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_org, None)
        app.dependency_overrides.pop(get_current_user, None)


def _membership(role: str = "admin"):
    return SimpleNamespace(role=role, is_active=True)


class TestAPIKeyEndpoints:
    def test_create_key_returns_raw_secret_once_and_logs_audit(self):
        expires_at = datetime(2026, 4, 30, tzinfo=timezone.utc)
        created_record = SimpleNamespace(
            id="key_123",
            org_id="org_test",
            name="CI Key",
            key_prefix="aiev1.fixedprefx",
            expires_at=expires_at,
        )

        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership()),
                ),
                patch(
                    "app.services.api_keys.generate_raw_key",
                    return_value="aiev1.fixedprefx.secretmaterial",
                ),
                patch(
                    "app.repositories.api_key_repository.APIKeyRepository.create",
                    new=AsyncMock(return_value=created_record),
                ) as create_mock,
                patch(
                    "app.repositories.audit_repository.AuditRepository.log",
                    new=AsyncMock(return_value=SimpleNamespace(id="audit_1")),
                ) as audit_log_mock,
            ):
                async with _test_app() as client:
                    resp = await client.post(
                        "/api/v1/api-keys",
                        json={
                            "name": "CI Key",
                            "scopes": {"runs": "write"},
                            "expires_at": expires_at.isoformat(),
                        },
                    )

            assert resp.status_code == 201, resp.text
            body = resp.json()
            assert body["id"] == "key_123"
            assert body["raw_key"] == "aiev1.fixedprefx.secretmaterial"
            assert "runs:write" in body["scopes"]
            create_kwargs = create_mock.await_args.kwargs
            assert create_kwargs["key_hash"] != body["raw_key"]
            assert "raw_key" not in create_kwargs
            audit_kwargs = audit_log_mock.await_args.kwargs
            assert audit_kwargs["action"] == "api_key.created"
            assert audit_kwargs["target_id"] == "key_123"

        _run(_test())

    def test_list_keys_omits_raw_secret(self):
        listed = [
            SimpleNamespace(
                id="key_1",
                name="Automation",
                key_prefix="aiev1.listprefix",
                scopes={"runs": "write"},
                is_active=True,
                request_count=4,
                last_used_at=None,
                expires_at=None,
            )
        ]

        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership()),
                ),
                patch(
                    "app.repositories.api_key_repository.APIKeyRepository.list_for_org",
                    new=AsyncMock(return_value=listed),
                ),
            ):
                async with _test_app() as client:
                    resp = await client.get("/api/v1/api-keys")

            assert resp.status_code == 200
            body = resp.json()
            assert body[0]["id"] == "key_1"
            assert body[0]["request_count"] == 4
            assert "raw_key" not in body[0]

        _run(_test())

    def test_revoke_key_logs_audit(self):
        existing = SimpleNamespace(
            id="key_1",
            name="Automation",
            key_prefix="aiev1.revokeprefix",
            is_active=True,
        )
        revoked = SimpleNamespace(
            id="key_1",
            name="Automation",
            key_prefix="aiev1.revokeprefix",
            is_active=False,
        )

        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership()),
                ),
                patch(
                    "app.repositories.api_key_repository.APIKeyRepository.get_by_id",
                    new=AsyncMock(return_value=existing),
                ),
                patch(
                    "app.repositories.api_key_repository.APIKeyRepository.revoke",
                    new=AsyncMock(return_value=revoked),
                ),
                patch(
                    "app.repositories.audit_repository.AuditRepository.log",
                    new=AsyncMock(return_value=SimpleNamespace(id="audit_2")),
                ) as audit_log_mock,
            ):
                async with _test_app() as client:
                    resp = await client.post("/api/v1/api-keys/key_1/revoke")

            assert resp.status_code == 200
            assert resp.json() == {"id": "key_1", "is_active": False}
            audit_kwargs = audit_log_mock.await_args.kwargs
            assert audit_kwargs["action"] == "api_key.revoked"
            assert audit_kwargs["target_id"] == "key_1"

        _run(_test())

    def test_failed_verification_logs_audit(self):
        async def _test():
            with (
                patch(
                    "app.repositories.membership_repository.MembershipRepository.get_member",
                    new=AsyncMock(return_value=_membership()),
                ),
                patch(
                    "app.repositories.api_key_repository.APIKeyRepository.find_by_prefix",
                    new=AsyncMock(return_value=[]),
                ),
                patch(
                    "app.repositories.audit_repository.AuditRepository.log",
                    new=AsyncMock(return_value=SimpleNamespace(id="audit_3")),
                ) as audit_log_mock,
            ):
                async with _test_app() as client:
                    resp = await client.post(
                        "/api/v1/api-keys/verify",
                        json={"raw_key": "aiev1.invalidprefix.secret"},
                    )

            assert resp.status_code == 200
            assert resp.json()["valid"] is False
            audit_kwargs = audit_log_mock.await_args.kwargs
            assert audit_kwargs["action"] == "api_key.verification_failed"
            assert audit_kwargs["target_id"].startswith("aiev1.")

        _run(_test())
