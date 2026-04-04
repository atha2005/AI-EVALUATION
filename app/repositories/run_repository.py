"""Repository for EvalRun records.

All read/write operations are scoped by ``org_id`` from verified auth
context to enforce multi-tenant isolation.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import BehavioralAnomalyRecord, BehavioralFingerprintRecord, EvalRun
from app.repositories.base import BaseRepository


class RunRepository(BaseRepository):
    """CRUD operations for EvalRun records."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def create(
        self,
        *,
        org_id: str,
        run_id: str,
        model_name: str,
        domain: str | None = None,
        eval_mode: str = "balanced",
        model_id: str | None = None,
        metrics: dict[str, Any] | None = None,
        status: str = "PENDING",
    ) -> EvalRun:
        """Persist and return a new EvalRun record."""
        run = EvalRun(
            org_id=org_id,
            run_id=run_id,
            model_name=model_name,
            domain=domain,
            eval_mode=eval_mode,
            model_id=model_id,
            metrics=metrics or {},
            status=status,
        )
        self._session.add(run)
        await self._session.flush()
        return run

    async def get_by_run_id(self, org_id: str, run_id: str) -> EvalRun | None:
        """Fetch a run by its pipeline run_id, scoped to org."""
        result = await self._session.execute(
            select(EvalRun).where(
                EvalRun.run_id == run_id,
                EvalRun.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_pk(self, org_id: str, run_pk: str) -> EvalRun | None:
        """Fetch a run by its internal primary key, scoped to org."""
        result = await self._session.execute(
            select(EvalRun).where(
                EvalRun.id == run_pk,
                EvalRun.org_id == org_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_org(
        self,
        org_id: str,
        *,
        limit: int = 50,
        offset: int = 0,
        status: str | None = None,
    ) -> list[EvalRun]:
        """Return paginated runs for an organization."""
        stmt = (
            select(EvalRun)
            .where(EvalRun.org_id == org_id)
            .order_by(EvalRun.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if status is not None:
            stmt = stmt.where(EvalRun.status == status)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def update_status(
        self,
        org_id: str,
        run_id: str,
        *,
        status: str,
        error_message: str | None = None,
    ) -> EvalRun | None:
        """Transition a run to a new status."""
        run = await self.get_by_run_id(org_id, run_id)
        if run is None:
            return None
        run.status = status
        if error_message is not None:
            run.error_message = error_message
        await self._session.flush()
        return run

    async def complete(
        self,
        org_id: str,
        run_id: str,
        *,
        metrics: dict[str, Any],
        completed_at: datetime | None = None,
    ) -> EvalRun | None:
        """Mark a run as COMPLETE and persist its aggregate metrics."""
        from datetime import timezone

        run = await self.get_by_run_id(org_id, run_id)
        if run is None:
            return None
        run.status = "COMPLETE"
        run.metrics = metrics
        run.completed_at = completed_at or datetime.now(timezone.utc)
        await self._session.flush()
        return run

    async def store_fingerprint(
        self,
        *,
        org_id: str,
        eval_run_id: str | None,
        model_name: str,
        vector: list[float],
        feature_names: list[str],
        extra: dict | None = None,
    ) -> BehavioralFingerprintRecord:
        """Persist a behavioral fingerprint record."""
        record = BehavioralFingerprintRecord(
            org_id=org_id,
            eval_run_id=eval_run_id,
            model_name=model_name,
            vector_json=vector,
            feature_names=feature_names,
            extra=extra or {},
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def store_anomaly(
        self,
        *,
        org_id: str,
        eval_run_id: str | None,
        model_name: str,
        anomaly_type: str,
        similarity_score: float,
        is_anomalous: bool,
        baseline_run_ids: list[str],
        details: dict | None = None,
    ) -> BehavioralAnomalyRecord:
        """Persist a behavioral anomaly detection record."""
        record = BehavioralAnomalyRecord(
            org_id=org_id,
            eval_run_id=eval_run_id,
            model_name=model_name,
            anomaly_type=anomaly_type,
            similarity_score=similarity_score,
            is_anomalous=is_anomalous,
            baseline_run_ids=baseline_run_ids,
            details=details or {},
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def get_recent_fingerprints(
        self,
        org_id: str,
        model_name: str,
        *,
        limit: int = 10,
    ) -> list[BehavioralFingerprintRecord]:
        """Fetch recent fingerprints for anomaly detection baseline."""
        from sqlalchemy import select as sa_select

        result = await self._session.execute(
            sa_select(BehavioralFingerprintRecord)
            .where(
                BehavioralFingerprintRecord.org_id == org_id,
                BehavioralFingerprintRecord.model_name == model_name,
            )
            .order_by(BehavioralFingerprintRecord.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
