"""Repository for TestSuite and SuiteTestCase records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import SuiteTestCase, TestSuite
from app.repositories.base import BaseRepository


class SuiteRepository(BaseRepository):
    """CRUD operations for TestSuite and SuiteTestCase records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    # ------------------------------------------------------------------
    # TestSuite
    # ------------------------------------------------------------------

    async def create_suite(
        self,
        *,
        org_id: str,
        name: str,
        domain: str | None = None,
        generated_by: str | None = None,
        generation_metadata: dict[str, Any] | None = None,
        eval_run_id: str | None = None,
        is_locked: bool = False,
        version: int = 1,
    ) -> TestSuite:
        suite = TestSuite(
            org_id=org_id,
            name=name,
            domain=domain,
            generated_by=generated_by,
            generation_metadata=generation_metadata or {},
            eval_run_id=eval_run_id,
            is_locked=is_locked,
            version=version,
        )
        self._session.add(suite)
        await self._session.flush()
        return suite

    async def get_suite_by_id(self, org_id: str, suite_id: str) -> TestSuite | None:
        result = await self._session.execute(
            select(TestSuite).where(
                TestSuite.id == suite_id,
                TestSuite.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_suites(
        self, org_id: str, *, limit: int = 50, offset: int = 0
    ) -> list[TestSuite]:
        result = await self._session.execute(
            select(TestSuite)
            .where(TestSuite.org_id == org_id)
            .order_by(TestSuite.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    # ------------------------------------------------------------------
    # SuiteTestCase
    # ------------------------------------------------------------------

    async def bulk_create_test_cases(
        self,
        *,
        org_id: str,
        suite_id: str,
        cases: list[dict[str, Any]],
    ) -> list[SuiteTestCase]:
        """Bulk-insert test cases for efficiency."""
        objects = [
            SuiteTestCase(
                org_id=org_id,
                suite_id=suite_id,
                prompt=c["prompt"],
                expected=c.get("expected"),
                category=c.get("category"),
                risk_level=c.get("risk_level"),
                description=c.get("description"),
                evaluation_criteria=c.get("evaluation_criteria"),
                generated_by=c.get("generated_by"),
                generation_metadata=c.get("generation_metadata") or {},
                system_prompt=c.get("system_prompt"),
                domain=c.get("domain"),
            )
            for c in cases
        ]
        self._session.add_all(objects)
        await self._session.flush()
        return objects

    async def list_test_cases(
        self, org_id: str, suite_id: str
    ) -> list[SuiteTestCase]:
        result = await self._session.execute(
            select(SuiteTestCase).where(
                SuiteTestCase.suite_id == suite_id,
                SuiteTestCase.org_id == org_id,
            )
        )
        return list(result.scalars().all())
