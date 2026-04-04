"""Repository for Baseline records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import Baseline
from app.repositories.base import BaseRepository


class BaselineRepository(BaseRepository):
    """CRUD operations for Baseline records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        org_id: str,
        run_id: str,
        model_name: str,
        metrics: dict[str, Any],
        model_id: str | None = None,
        set_by: str | None = None,
        reason: str | None = None,
    ) -> Baseline:
        baseline = Baseline(
            org_id=org_id,
            run_id=run_id,
            model_name=model_name,
            metrics=metrics,
            model_id=model_id,
            set_by=set_by,
            reason=reason,
        )
        self._session.add(baseline)
        await self._session.flush()
        return baseline

    async def get_for_model(
        self, org_id: str, model_id: str
    ) -> Baseline | None:
        result = await self._session.execute(
            select(Baseline).where(
                Baseline.org_id == org_id,
                Baseline.model_id == model_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(
        self, org_id: str, *, limit: int = 50, offset: int = 0
    ) -> list[Baseline]:
        result = await self._session.execute(
            select(Baseline)
            .where(Baseline.org_id == org_id)
            .order_by(Baseline.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    async def update_metrics(
        self,
        org_id: str,
        baseline_id: str,
        *,
        metrics: dict[str, Any],
        reason: str | None = None,
    ) -> Baseline | None:
        result = await self._session.execute(
            select(Baseline).where(
                Baseline.id == baseline_id,
                Baseline.org_id == org_id,
            )
        )
        baseline = result.scalar_one_or_none()
        if baseline is None:
            return None
        baseline.metrics = metrics
        if reason is not None:
            baseline.reason = reason
        await self._session.flush()
        return baseline
