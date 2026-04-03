"""Repository for UsageRecord records."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import UsageRecord
from app.repositories.base import BaseRepository


class UsageRepository(BaseRepository):
    """Operations for usage counters per org per billing period."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def get_or_create(
        self, org_id: str, billing_period: str
    ) -> UsageRecord:
        """Fetch the usage record for this period, creating it if it doesn't exist."""
        result = await self._session.execute(
            select(UsageRecord).where(
                UsageRecord.org_id == org_id,
                UsageRecord.billing_period == billing_period,
            )
        )
        record = result.scalar_one_or_none()
        if record is None:
            record = UsageRecord(org_id=org_id, billing_period=billing_period)
            self._session.add(record)
            await self._session.flush()
        return record

    async def increment(
        self,
        org_id: str,
        billing_period: str,
        *,
        eval_runs: int = 0,
        test_cases_executed: int = 0,
        judge_calls: int = 0,
        storage_bytes: int = 0,
        api_requests: int = 0,
        llm_tokens_consumed: int = 0,
    ) -> UsageRecord:
        """Atomically increment usage counters for a billing period."""
        record = await self.get_or_create(org_id, billing_period)
        if eval_runs:
            record.eval_runs += eval_runs
        if test_cases_executed:
            record.test_cases_executed += test_cases_executed
        if judge_calls:
            record.judge_calls += judge_calls
        if storage_bytes:
            record.storage_bytes += storage_bytes
        if api_requests:
            record.api_requests += api_requests
        if llm_tokens_consumed:
            record.llm_tokens_consumed += llm_tokens_consumed
        await self._session.flush()
        return record

    async def list_for_org(self, org_id: str) -> list[UsageRecord]:
        result = await self._session.execute(
            select(UsageRecord)
            .where(UsageRecord.org_id == org_id)
            .order_by(UsageRecord.billing_period.desc())
        )
        return list(result.scalars().all())
