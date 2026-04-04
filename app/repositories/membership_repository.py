"""Repository for Membership records."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Membership
from app.repositories.base import BaseRepository


class MembershipRepository(BaseRepository):
    """CRUD operations for organization membership records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def add_member(
        self,
        *,
        org_id: str,
        user_id: str,
        role: str = "member",
    ) -> Membership:
        member = Membership(org_id=org_id, user_id=user_id, role=role)
        self._session.add(member)
        await self._session.flush()
        return member

    async def get_member(self, org_id: str, user_id: str) -> Membership | None:
        result = await self._session.execute(
            select(Membership).where(
                Membership.org_id == org_id,
                Membership.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_role(self, org_id: str, user_id: str) -> str | None:
        """Return the role string for a user in an org, or None if not a member."""
        member = await self.get_member(org_id, user_id)
        return member.role if member else None

    async def list_members(self, org_id: str, *, active_only: bool = True) -> list[Membership]:
        stmt = select(Membership).where(Membership.org_id == org_id)
        if active_only:
            stmt = stmt.where(Membership.is_active == True)  # noqa: E712
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def deactivate(self, org_id: str, user_id: str) -> Membership | None:
        member = await self.get_member(org_id, user_id)
        if member is None:
            return None
        member.is_active = False
        await self._session.flush()
        return member

    async def update_role(self, org_id: str, user_id: str, *, role: str) -> Membership | None:
        member = await self.get_member(org_id, user_id)
        if member is None:
            return None
        member.role = role
        await self._session.flush()
        return member
