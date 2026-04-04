"""Model/provider-related endpoints.

Registers routes under /api/v1/models as well as legacy /api/ aliases.
Adds behavioral fingerprint history and anomaly summary endpoints (P3-065).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from api.deps import get_current_org
from app.database import get_db_context
from app.models.db_models import Organization
from app.repositories.run_repository import RunRepository


router = APIRouter(tags=["models"])


# ---------------------------------------------------------------------------
# Response schemas for fingerprint / anomaly history
# ---------------------------------------------------------------------------


class FingerprintHistoryItem(BaseModel):
    id: str
    eval_run_id: str | None
    model_name: str
    vector_length: int
    created_at: str
    extra: dict[str, Any] = {}


class FingerprintHistoryResponse(BaseModel):
    model_name: str
    org_id: str
    items: list[FingerprintHistoryItem]
    total: int


class AnomalySummaryItem(BaseModel):
    id: str
    eval_run_id: str | None
    anomaly_type: str
    similarity_score: float
    is_anomalous: bool
    created_at: str


class AnomalySummaryResponse(BaseModel):
    model_name: str
    org_id: str
    items: list[AnomalySummaryItem]
    total: int
    anomalous_count: int


class DiffPreviewResponse(BaseModel):
    run_id: str
    org_id: str
    has_fingerprint: bool
    fingerprint_id: str | None
    vector_length: int


# ---------------------------------------------------------------------------
# Fingerprint history endpoint
# ---------------------------------------------------------------------------


@router.get("/api/v1/models/{model_name}/fingerprints", response_model=FingerprintHistoryResponse)
async def get_fingerprint_history(
    model_name: str,
    limit: int = Query(default=20, ge=1, le=100),
    org: Organization = Depends(get_current_org),
) -> FingerprintHistoryResponse:
    """Return ordered fingerprint history for a model scoped to the org.

    Items are ordered newest-first.  Use ``limit`` to cap the result size.
    """
    async with get_db_context() as session:
        repo = RunRepository(session)
        records = await repo.get_recent_fingerprints(org.id, model_name, limit=limit)

    items = [
        FingerprintHistoryItem(
            id=r.id,
            eval_run_id=r.eval_run_id,
            model_name=r.model_name,
            vector_length=len(r.vector_json) if r.vector_json else 0,
            created_at=r.created_at.isoformat(),
            extra=r.extra or {},
        )
        for r in records
    ]
    return FingerprintHistoryResponse(
        model_name=model_name,
        org_id=org.id,
        items=items,
        total=len(items),
    )


# ---------------------------------------------------------------------------
# Anomaly summary endpoint
# ---------------------------------------------------------------------------


@router.get("/api/v1/models/{model_name}/anomalies", response_model=AnomalySummaryResponse)
async def get_anomaly_summary(
    model_name: str,
    limit: int = Query(default=20, ge=1, le=100),
    org: Organization = Depends(get_current_org),
) -> AnomalySummaryResponse:
    """Return recent anomaly detection records for a model."""
    from sqlalchemy import select

    from app.models.db_models import BehavioralAnomalyRecord

    async with get_db_context() as session:
        result = await session.execute(
            select(BehavioralAnomalyRecord)
            .where(
                BehavioralAnomalyRecord.org_id == org.id,
                BehavioralAnomalyRecord.model_name == model_name,
            )
            .order_by(BehavioralAnomalyRecord.created_at.desc())
            .limit(limit)
        )
        records = list(result.scalars().all())

    items = [
        AnomalySummaryItem(
            id=r.id,
            eval_run_id=r.eval_run_id,
            anomaly_type=r.anomaly_type,
            similarity_score=r.similarity_score,
            is_anomalous=r.is_anomalous,
            created_at=r.created_at.isoformat(),
        )
        for r in records
    ]
    anomalous_count = sum(1 for r in records if r.is_anomalous)
    return AnomalySummaryResponse(
        model_name=model_name,
        org_id=org.id,
        items=items,
        total=len(items),
        anomalous_count=anomalous_count,
    )


# ---------------------------------------------------------------------------
# Run-scoped diff preview endpoint
# ---------------------------------------------------------------------------


@router.get("/api/v1/runs/{run_id}/diff-preview", response_model=DiffPreviewResponse)
async def get_diff_preview(
    run_id: str,
    org: Organization = Depends(get_current_org),
) -> DiffPreviewResponse:
    """Return fingerprint metadata for a run — used by the comparison UI."""
    from sqlalchemy import select

    from app.models.db_models import BehavioralFingerprintRecord

    async with get_db_context() as session:
        result = await session.execute(
            select(BehavioralFingerprintRecord)
            .where(
                BehavioralFingerprintRecord.org_id == org.id,
                BehavioralFingerprintRecord.eval_run_id == run_id,
            )
            .limit(1)
        )
        record = result.scalar_one_or_none()

    if record is None:
        return DiffPreviewResponse(
            run_id=run_id,
            org_id=org.id,
            has_fingerprint=False,
            fingerprint_id=None,
            vector_length=0,
        )
    return DiffPreviewResponse(
        run_id=run_id,
        org_id=org.id,
        has_fingerprint=True,
        fingerprint_id=record.id,
        vector_length=len(record.vector_json) if record.vector_json else 0,
    )


def _register(main_app_module):
    """Attach v1 alias routes using handler functions from api/main.py."""
    router.add_api_route(
        "/api/v1/validate-key",
        main_app_module.validate_key,
        methods=["POST"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/leaderboard",
        main_app_module.get_leaderboard,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/status",
        main_app_module.get_status,
        methods=["GET"],
        response_model=None,
    )
