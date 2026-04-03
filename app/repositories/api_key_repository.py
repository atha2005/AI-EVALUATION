"""Repository for APIKey records.

Raw secret material is never returned.  Only the prefix and hash are
persisted so callers must hash on the application layer before calling
``create`` or ``verify``.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import APIKey
from app.repositories.base import BaseRepository


class APIKeyRepository(BaseRepository):
    """CRUD operations for scoped API key records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        org_id: str,
        name: str,
        key_prefix: str,
        key_hash: str,
        scopes: dict | None = None,
        expires_at: datetime | None = None,
    ) -> APIKey:
        """Persist a new API key.  The raw secret must be hashed before calling this."""
        key = APIKey(
            org_id=org_id,
            name=name,
            key_prefix=key_prefix,
            key_hash=key_hash,
            scopes=scopes or {},
            expires_at=expires_at,
        )
        self._session.add(key)
        await self._session.flush()
        return key

    async def get_by_id(self, org_id: str, key_id: str) -> APIKey | None:
        result = await self._session.execute(
            select(APIKey).where(
                APIKey.id == key_id,
                APIKey.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(
        self, org_id: str, *, active_only: bool = True
    ) -> list[APIKey]:
        stmt = select(APIKey).where(APIKey.org_id == org_id)
        if active_only:
            stmt = stmt.where(APIKey.is_active == True)  # noqa: E712
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def revoke(self, org_id: str, key_id: str) -> APIKey | None:
        """Deactivate a key so it can no longer authenticate requests."""
        key = await self.get_by_id(org_id, key_id)
        if key is None:
            return None
        key.is_active = False
        await self._session.flush()
        return key

    async def touch(self, key_id: str) -> None:
        """Update last_used_at and the persisted request counter."""
        from datetime import timezone
        result = await self._session.execute(
            select(APIKey).where(APIKey.id == key_id)
        )
        key = result.scalar_one_or_none()
        if key is not None:
            key.last_used_at = datetime.now(timezone.utc)
            key.request_count += 1
            await self._session.flush()

    async def find_by_prefix(self, org_id: str, key_prefix: str) -> list[APIKey]:
        """Return active keys matching a prefix so callers can verify the hash."""
        result = await self._session.execute(
            select(APIKey).where(
                APIKey.org_id == org_id,
                APIKey.key_prefix == key_prefix,
                APIKey.is_active == True,  # noqa: E712
            )
        )
        return list(result.scalars().all())
