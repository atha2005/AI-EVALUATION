"""Repository for AuditLog records."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import AuditLog
from app.repositories.base import BaseRepository


class AuditRepository(BaseRepository):
    """Append-only persistence for tenant-scoped audit events."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def log(
        self,
        *,
        org_id: str,
        actor_id: str | None,
        action: str,
        target_type: str,
        target_id: str,
        actor_type: str = "system",
        actor_email: str | None = None,
        action_metadata: dict[str, Any] | None = None,
        eval_run_id: str | None = None,
        model_id: str | None = None,
        policy_decision_id: str | None = None,
        baseline_id: str | None = None,
    ) -> AuditLog:
        """Append an audit event."""
        entry = AuditLog(
            org_id=org_id,
            actor_id=actor_id,
            actor_type=actor_type,
            actor_email=actor_email,
            action=action,
            target_type=target_type,
            target_id=target_id,
            action_metadata=action_metadata or {},
            eval_run_id=eval_run_id,
            model_id=model_id,
            policy_decision_id=policy_decision_id,
            baseline_id=baseline_id,
        )
        self._session.add(entry)
        await self._session.flush()
        return entry

    async def list_for_org(
        self,
        org_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
        action: str | None = None,
        target_type: str | None = None,
    ) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.org_id == org_id)
            .order_by(AuditLog.occurred_at.desc())
            .limit(limit)
            .offset(offset)
        )
        if action is not None:
            stmt = stmt.where(AuditLog.action == action)
        if target_type is not None:
            stmt = stmt.where(AuditLog.target_type == target_type)
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
