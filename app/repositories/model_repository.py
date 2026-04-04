"""Repository for AIModel records.

All read/write operations are scoped by ``org_id`` from verified auth
context to enforce multi-tenant isolation.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import AIModel
from app.repositories.base import BaseRepository


class ModelRepository(BaseRepository):
    """CRUD operations for AIModel records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        org_id: str,
        model_id: str,
        model_name: str,
        provider: str,
        provider_model_id: str | None = None,
        version: str | None = None,
        parameters: dict | None = None,
        provider_metadata: dict | None = None,
    ) -> AIModel:
        """Persist and return a new AIModel record."""
        model = AIModel(
            org_id=org_id,
            model_id=model_id,
            model_name=model_name,
            provider=provider,
            provider_model_id=provider_model_id,
            version=version,
            parameters=parameters or {},
            provider_metadata=provider_metadata or {},
        )
        self._session.add(model)
        await self._session.flush()
        return model

    async def get_by_id(self, org_id: str, model_pk: str) -> AIModel | None:
        """Fetch a model by its internal primary key, scoped to org."""
        result = await self._session.execute(
            select(AIModel).where(
                AIModel.id == model_pk,
                AIModel.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_model_id(self, org_id: str, model_id: str) -> AIModel | None:
        """Fetch a model by its unique model_id, scoped to org."""
        result = await self._session.execute(
            select(AIModel).where(
                AIModel.model_id == model_id,
                AIModel.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(self, org_id: str, *, active_only: bool = False) -> list[AIModel]:
        """Return all models for an organization."""
        stmt = select(AIModel).where(AIModel.org_id == org_id)
        if active_only:
            stmt = stmt.where(AIModel.is_active.is_(True))
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update(
        self,
        org_id: str,
        model_pk: str,
        *,
        is_active: bool | None = None,
        version: str | None = None,
        parameters: dict | None = None,
        provider_metadata: dict | None = None,
    ) -> AIModel | None:
        """Update mutable fields on a model record."""
        model = await self.get_by_id(org_id, model_pk)
        if model is None:
            return None
        if is_active is not None:
            model.is_active = is_active
        if version is not None:
            model.version = version
        if parameters is not None:
            model.parameters = parameters
        if provider_metadata is not None:
            model.provider_metadata = provider_metadata
        await self._session.flush()
        return model
