"""Repository for PolicyDecision records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import PolicyDecision
from app.repositories.base import BaseRepository


class PolicyRepository(BaseRepository):
    """CRUD operations for PolicyDecision records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        org_id: str,
        eval_run_id: str,
        run_id: str,
        model_name: str,
        passed: bool,
        gate_results: dict[str, Any] | None = None,
        metrics: dict[str, Any] | None = None,
        model_id: str | None = None,
    ) -> PolicyDecision:
        decision = PolicyDecision(
            org_id=org_id,
            eval_run_id=eval_run_id,
            run_id=run_id,
            model_name=model_name,
            passed=passed,
            gate_results=gate_results or {},
            metrics=metrics or {},
            model_id=model_id,
        )
        self._session.add(decision)
        await self._session.flush()
        return decision

    async def get_by_run_id(self, org_id: str, eval_run_id: str) -> PolicyDecision | None:
        result = await self._session.execute(
            select(PolicyDecision).where(
                PolicyDecision.eval_run_id == eval_run_id,
                PolicyDecision.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(
        self,
        org_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        passed: bool | None = None,
    ) -> list[PolicyDecision]:
        stmt = (
            select(PolicyDecision)
            .where(PolicyDecision.org_id == org_id)
            .order_by(PolicyDecision.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if passed is not None:
            stmt = stmt.where(PolicyDecision.passed == passed)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
