"""P3-026 – integration tests for the organization sync endpoint."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


def _run(coro):
    return asyncio.run(coro)


@asynccontextmanager
async def _test_app(*, claims: ClerkClaims):
    from api.main import app
    from api.deps import get_current_claims
    from app.database import get_db

    async def _override_db():
        yield MagicMock(name="db_session", commit=AsyncMock())

    async def _override_claims():
        return claims

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_claims] = _override_claims
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_claims, None)


class TestSyncCreatesNewOrg:
    def test_sync_creates_new_org_and_owner_membership(self):
        claims = ClerkClaims(user_id="user_test123", org_id="org_abc123", email="test@example.com")
        created_org = SimpleNamespace(
            id="org_internal_1",
            external_org_id="org_abc123",
            name="Acme Corp",
            slug="acme",
        )

        async def _test():
            from app.repositories.membership_repository import MembershipRepository
            from app.repositories.organization_repository import OrganizationRepository

            create_mock = AsyncMock(return_value=created_org)
            add_member_mock = AsyncMock()

            with (
                patch.object(
                    OrganizationRepository,
                    "get_by_external_id",
                    new=AsyncMock(return_value=None),
                ),
                patch.object(
                    OrganizationRepository,
                    "create",
                    new=create_mock,
                ),
                patch.object(
                    MembershipRepository,
                    "get_member",
                    new=AsyncMock(return_value=None),
                ),
                patch.object(
                    MembershipRepository,
                    "add_member",
                    new=add_member_mock,
                ),
            ):
                async with _test_app(claims=claims) as client:
                    resp = await client.post(
                        "/api/v1/auth/sync",
                        json={
                            "external_org_id": "org_abc123",
                            "name": "Acme Corp",
                            "slug": "acme",
                        },
                    )

            assert resp.status_code == 200
            body = resp.json()
            assert body["id"] == "org_internal_1"
            assert body["created"] is True
            create_mock.assert_awaited_once()
            add_member_mock.assert_awaited_once_with(
                org_id="org_internal_1",
                user_id="user_test123",
                role="owner",
            )

        _run(_test())


class TestSyncUpdatesExistingOrg:
    def test_sync_updates_existing_org_without_recreating_membership(self):
        claims = ClerkClaims(user_id="user_test123", org_id="org_existing", email="test@example.com")
        existing_org = SimpleNamespace(
            id="org_internal_2",
            external_org_id="org_existing",
            name="Before",
            slug="before",
        )
        refreshed_org = SimpleNamespace(
            id="org_internal_2",
            external_org_id="org_existing",
            name="After",
            slug="after",
        )
        existing_membership = SimpleNamespace(is_active=True)

        async def _test():
            from app.repositories.membership_repository import MembershipRepository
            from app.repositories.organization_repository import OrganizationRepository

            update_mock = AsyncMock(return_value=refreshed_org)
            add_member_mock = AsyncMock()

            with (
                patch.object(
                    OrganizationRepository,
                    "get_by_external_id",
                    new=AsyncMock(return_value=existing_org),
                ),
                patch.object(
                    OrganizationRepository,
                    "update",
                    new=update_mock,
                ),
                patch.object(
                    OrganizationRepository,
                    "get_by_id",
                    new=AsyncMock(return_value=refreshed_org),
                ),
                patch.object(
                    MembershipRepository,
                    "get_member",
                    new=AsyncMock(return_value=existing_membership),
                ),
                patch.object(
                    MembershipRepository,
                    "add_member",
                    new=add_member_mock,
                ),
            ):
                async with _test_app(claims=claims) as client:
                    resp = await client.post(
                        "/api/v1/auth/sync",
                        json={
                            "external_org_id": "org_existing",
                            "name": "After",
                            "slug": "after",
                        },
                    )

            assert resp.status_code == 200
            body = resp.json()
            assert body["created"] is False
            assert body["name"] == "After"
            update_mock.assert_awaited_once_with("org_internal_2", name="After", slug="after")
            add_member_mock.assert_not_called()

        _run(_test())


class TestSyncGuardrails:
    def test_sync_rejects_mismatched_authenticated_org(self):
        claims = ClerkClaims(user_id="user_test123", org_id="org_claim", email="test@example.com")

        async def _test():
            async with _test_app(claims=claims) as client:
                resp = await client.post(
                    "/api/v1/auth/sync",
                    json={
                        "external_org_id": "org_body",
                        "name": "Mismatch Inc",
                    },
                )

            assert resp.status_code == 403
            assert "does not match" in resp.json()["detail"]

        _run(_test())

    def test_sync_requires_auth_when_override_removed(self):
        async def _test():
            from api.main import app
            from app.database import get_db

            async def _override_db():
                yield MagicMock(name="db_session", commit=AsyncMock())

            app.dependency_overrides[get_db] = _override_db
            try:
                transport = ASGITransport(app=app)
                async with AsyncClient(transport=transport, base_url="http://test") as client:
                    resp = await client.post(
                        "/api/v1/auth/sync",
                        json={"external_org_id": "org_no_auth", "name": "No Auth"},
                    )
            finally:
                app.dependency_overrides.pop(get_db, None)

            assert resp.status_code == 401
            assert "authorization token" in resp.json()["detail"]

        _run(_test())
