"""Repository for EvalResult records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import EvalResult
from app.repositories.base import BaseRepository


class ResultRepository(BaseRepository):
    """CRUD operations for EvalResult records with bulk insert support."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def bulk_create(
        self,
        *,
        org_id: str,
        eval_run_id: str,
        results: list[dict[str, Any]],
    ) -> list[EvalResult]:
        """Bulk-insert evaluation results for a run."""
        objects = [
            EvalResult(
                org_id=org_id,
                eval_run_id=eval_run_id,
                test_case_id=r.get("test_case_id"),
                prompt=r["prompt"],
                expected=r.get("expected"),
                response_text=r.get("response_text"),
                category=r.get("category"),
                risk_level=r.get("risk_level"),
                metric=r.get("metric"),
                score=r.get("score"),
                passed=r.get("passed"),
                reason=r.get("reason"),
                signals=r.get("signals") or {},
                evaluated_by=r.get("evaluated_by"),
                judge_model=r.get("judge_model"),
                judge_prompt=r.get("judge_prompt"),
                judge_response=r.get("judge_response"),
                judge_metadata=r.get("judge_metadata") or {},
                latency_ms=r.get("latency_ms"),
                error_message=r.get("error_message"),
            )
            for r in results
        ]
        self._session.add_all(objects)
        await self._session.flush()
        return objects

    async def list_for_run(
        self,
        org_id: str,
        eval_run_id: str,
        *,
        category: str | None = None,
        passed: bool | None = None,
    ) -> list[EvalResult]:
        """Fetch results for a run, scoped by org, with optional filters."""
        stmt = select(EvalResult).where(
            EvalResult.eval_run_id == eval_run_id,
            EvalResult.org_id == org_id,
        )
        if category is not None:
            stmt = stmt.where(EvalResult.category == category)
        if passed is not None:
            stmt = stmt.where(EvalResult.passed == passed)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_id(self, org_id: str, result_id: str) -> EvalResult | None:
        result = await self._session.execute(
            select(EvalResult).where(
                EvalResult.id == result_id,
                EvalResult.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()
