"""Repository for Organization records.

Organization bootstrap may use the Clerk external org id because the
internal UUID doesn't exist yet.  All other repositories require ``org_id``
(internal UUID) for every read/write path.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Organization
from app.repositories.base import BaseRepository


class OrganizationRepository(BaseRepository):
    """CRUD operations for Organization records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        name: str,
        external_org_id: str | None = None,
        slug: str | None = None,
    ) -> Organization:
        """Persist and return a new Organization."""
        org = Organization(name=name, external_org_id=external_org_id, slug=slug)
        self._session.add(org)
        await self._session.flush()
        return org

    async def get_by_id(self, org_id: str) -> Organization | None:
        """Fetch an organization by its internal UUID."""
        result = await self._session.execute(
            select(Organization).where(Organization.id == org_id)
        )
        return result.scalar_one_or_none()

    async def get_by_external_id(self, external_org_id: str) -> Organization | None:
        """Fetch an organization by its Clerk external org id."""
        result = await self._session.execute(
            select(Organization).where(Organization.external_org_id == external_org_id)
        )
        return result.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Organization | None:
        """Fetch an organization by its slug."""
        result = await self._session.execute(
            select(Organization).where(Organization.slug == slug)
        )
        return result.scalar_one_or_none()

    async def list_all(self) -> list[Organization]:
        """Return all organizations (admin-only path)."""
        result = await self._session.execute(select(Organization))
        return list(result.scalars().all())

    async def update(
        self,
        org_id: str,
        *,
        name: str | None = None,
        slug: str | None = None,
    ) -> Organization | None:
        """Update mutable fields on an organization."""
        org = await self.get_by_id(org_id)
        if org is None:
            return None
        if name is not None:
            org.name = name
        if slug is not None:
            org.slug = slug
        await self._session.flush()
        return org
