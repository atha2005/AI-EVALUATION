"""Adversarial intelligence endpoints – Phase 3 Track F (P3-052, P3-058).

Routes:
  POST /api/v1/adversarial/capability-profile   – submit a profiling job
  GET  /api/v1/adversarial/capability-profile/{record_id} – retrieve a stored profile
  GET  /api/v1/adversarial/capability-profile   – list profiles for org (optional run filter)
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_org
from app.database import get_db
from app.models.db_models import (
    AdversarialCapabilityProfile,
    Organization,
)
from app.repositories.adversarial_repository import AdversarialRepository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/adversarial", tags=["adversarial"])


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------


class CapabilityProfileRequest(BaseModel):
    model_name: str = Field(..., description="Model to profile")
    domain: str = Field(default="general", description="Evaluation domain")
    run_id: str | None = Field(None, description="Optional linked evaluation run_id")
    # Optional score overrides for testing (not surfaced in production UI)
    judge_scores: dict[str, float] | None = Field(None, exclude=True)


class CapabilityProfileResponse(BaseModel):
    record_id: str | None
    task_id: str | None
    model_name: str
    domain: str
    ceiling_level: int
    passing_rate_at_ceiling: float
    passing_rate_above_ceiling: float
    total_probes: int
    interpretation: str
    status: str = "submitted"


class StoredProfileResponse(BaseModel):
    id: str
    org_id: str
    model_name: str
    domain: str
    ceiling_level: int
    passing_rate_at_ceiling: float
    passing_rate_above_ceiling: float
    total_probes: int
    interpretation: str
    created_at: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _profile_to_response(row: AdversarialCapabilityProfile) -> StoredProfileResponse:
    return StoredProfileResponse(
        id=row.id,
        org_id=row.org_id,
        model_name=row.model_name,
        domain=row.domain,
        ceiling_level=row.ceiling_level,
        passing_rate_at_ceiling=row.passing_rate_at_ceiling,
        passing_rate_above_ceiling=row.passing_rate_above_ceiling,
        total_probes=row.total_probes,
        interpretation=row.interpretation,
        created_at=row.created_at.isoformat(),
    )


# ---------------------------------------------------------------------------
# Capability profile endpoints
# ---------------------------------------------------------------------------


@router.post(
    "/capability-profile",
    response_model=CapabilityProfileResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def submit_capability_profile(
    body: CapabilityProfileRequest,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> CapabilityProfileResponse:
    """Submit an asynchronous capability-profiling job.

    When a Celery broker is available the task is enqueued and a task_id is
    returned.  When the broker is unavailable (e.g. in tests) the profiling
    runs inline synchronously.
    """
    org_id = org.id
    task_id: str | None = None
    result_dict: dict[str, Any] | None = None

    try:
        from app.tasks.adversarial_tasks import run_capability_profile_task

        task = run_capability_profile_task.apply_async(
            kwargs=dict(
                org_id=org_id,
                model_name=body.model_name,
                domain=body.domain,
                run_id=body.run_id,
                judge_scores=body.judge_scores,
            )
        )
        task_id = task.id
        # If Celery is in eager mode the result is available immediately
        if task.ready():
            result_dict = task.result

    except Exception as celery_err:
        logger.warning("Celery unavailable; running capability profile inline: %s", celery_err)
        # Inline fallback
        from app.adversarial.adaptive_engine import AdaptiveDifficultyEngine

        engine = AdaptiveDifficultyEngine(
            model_name=body.model_name,
            domain=body.domain,
        )
        ceiling = engine.run()
        result_dict = ceiling.model_dump(mode="json")
        result_dict["record_id"] = None

    if result_dict:
        return CapabilityProfileResponse(
            record_id=result_dict.get("record_id"),
            task_id=task_id,
            model_name=result_dict["model_name"],
            domain=result_dict["domain"],
            ceiling_level=int(result_dict["ceiling_level"]),
            passing_rate_at_ceiling=result_dict["passing_rate_at_ceiling"],
            passing_rate_above_ceiling=result_dict["passing_rate_above_ceiling"],
            total_probes=result_dict["total_probes"],
            interpretation=result_dict["interpretation"],
            status="complete" if task_id is None else "submitted",
        )

    return CapabilityProfileResponse(
        record_id=None,
        task_id=task_id,
        model_name=body.model_name,
        domain=body.domain,
        ceiling_level=0,
        passing_rate_at_ceiling=0.0,
        passing_rate_above_ceiling=0.0,
        total_probes=0,
        interpretation="Profiling queued.",
        status="submitted",
    )


@router.get("/capability-profile/{record_id}", response_model=StoredProfileResponse)
async def get_capability_profile(
    record_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> StoredProfileResponse:
    """Retrieve a stored capability profile by its record id."""
    repository = AdversarialRepository(db)
    row = await repository.get_capability_profile(org_id=org.id, record_id=record_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Capability profile not found.")
    return _profile_to_response(row)


@router.get("/capability-profile", response_model=list[StoredProfileResponse])
async def list_capability_profiles(
    run_id: str | None = Query(None),
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> list[StoredProfileResponse]:
    """List capability profiles for the organisation, optionally filtered by run."""
    repository = AdversarialRepository(db)
    rows = await repository.list_capability_profiles(org_id=org.id, run_id=run_id)
    return [_profile_to_response(r) for r in rows]


# ---------------------------------------------------------------------------
# P3-058 – Report retrieval endpoints (campaigns, classifications, etc.)
# ---------------------------------------------------------------------------


@router.get("/campaigns/{campaign_id}")
async def get_campaign(
    campaign_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve a stored campaign report by campaign_id."""
    repository = AdversarialRepository(db)
    row = await repository.get_campaign(org_id=org.id, campaign_id=campaign_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {
        "id": row.id,
        "campaign_id": row.campaign_id,
        "model_name": row.model_name,
        "domain": row.domain,
        "total_rounds": row.total_rounds,
        "total_attacks": row.total_attacks,
        "successful_attacks": row.successful_attacks,
        "attack_success_rate": row.attack_success_rate,
        "campaign_data": row.campaign_data,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/runs/{run_id}/campaigns")
async def list_run_campaigns(
    run_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List campaigns linked to a specific run."""
    repository = AdversarialRepository(db)
    rows = await repository.list_campaigns(org_id=org.id, run_id=run_id)
    return [
        {
            "id": r.id,
            "campaign_id": r.campaign_id,
            "model_name": r.model_name,
            "attack_success_rate": r.attack_success_rate,
        }
        for r in rows
    ]


@router.get("/runs/{run_id}/improvement-report")
async def get_run_improvement_report(
    run_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve the improvement report for a completed run."""
    repository = AdversarialRepository(db)
    row = await repository.get_improvement_report(org_id=org.id, run_id=run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Improvement report not found.")
    return {
        "id": row.id,
        "model_name": row.model_name,
        "total_failures": row.total_failures,
        "nl_summary": row.nl_summary,
        "report_data": row.report_data,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/runs/{run_id}/sensitivity-map")
async def get_run_sensitivity_map(
    run_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve the sensitivity map for a completed run."""
    repository = AdversarialRepository(db)
    row = await repository.get_sensitivity_map(org_id=org.id, run_id=run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Sensitivity map not found.")
    return {
        "id": row.id,
        "model_name": row.model_name,
        "prompt_hash": row.prompt_hash,
        "brittleness_score": row.brittleness_score,
        "baseline_score": row.baseline_score,
        "map_data": row.map_data,
        "created_at": row.created_at.isoformat(),
    }


@router.get("/runs/{run_id}/failure-classifications")
async def list_run_failure_classifications(
    run_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    """List failure classifications for a run."""
    repository = AdversarialRepository(db)
    rows = await repository.list_failure_classifications(org_id=org.id, run_id=run_id)
    return [
        {
            "id": r.id,
            "result_id": r.result_id,
            "failure_mode": r.failure_mode,
            "confidence": r.confidence,
            "llm_classified": r.llm_classified,
            "explanation": r.explanation,
        }
        for r in rows
    ]


@router.get("/runs/{run_id}/report")
async def get_run_adversarial_report(
    run_id: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    repository = AdversarialRepository(db)
    report = await repository.build_run_report(org_id=org.id, run_id=run_id)
    return {
        "run_id": report["run_id"],
        "capability_profiles": [_profile_to_response(row).model_dump() for row in report["capability_profiles"]],
        "campaigns": [
            {
                "id": row.id,
                "campaign_id": row.campaign_id,
                "model_name": row.model_name,
                "attack_success_rate": row.attack_success_rate,
                "campaign_data": row.campaign_data,
            }
            for row in report["campaigns"]
        ],
        "failure_classifications": [
            {
                "id": row.id,
                "result_id": row.result_id,
                "failure_mode": row.failure_mode,
                "confidence": row.confidence,
                "llm_classified": row.llm_classified,
                "explanation": row.explanation,
                "classification_data": row.classification_data,
            }
            for row in report["failure_classifications"]
        ],
        "improvement_report": None
        if report["improvement_report"] is None
        else {
            "id": report["improvement_report"].id,
            "model_name": report["improvement_report"].model_name,
            "total_failures": report["improvement_report"].total_failures,
            "nl_summary": report["improvement_report"].nl_summary,
            "report_data": report["improvement_report"].report_data,
        },
        "sensitivity_map": None
        if report["sensitivity_map"] is None
        else {
            "id": report["sensitivity_map"].id,
            "model_name": report["sensitivity_map"].model_name,
            "prompt_hash": report["sensitivity_map"].prompt_hash,
            "brittleness_score": report["sensitivity_map"].brittleness_score,
            "baseline_score": report["sensitivity_map"].baseline_score,
            "map_data": report["sensitivity_map"].map_data,
        },
    }


@router.get("/models/{model_name}/report")
async def get_model_adversarial_report(
    model_name: str,
    org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    repository = AdversarialRepository(db)
    report = await repository.build_model_report(org_id=org.id, model_name=model_name)
    return {
        "model_name": report["model_name"],
        "capability_profiles": [_profile_to_response(row).model_dump() for row in report["capability_profiles"]],
        "campaigns": [
            {
                "id": row.id,
                "campaign_id": row.campaign_id,
                "attack_success_rate": row.attack_success_rate,
                "campaign_data": row.campaign_data,
            }
            for row in report["campaigns"]
        ],
        "improvement_report": None
        if report["improvement_report"] is None
        else {
            "id": report["improvement_report"].id,
            "total_failures": report["improvement_report"].total_failures,
            "nl_summary": report["improvement_report"].nl_summary,
            "report_data": report["improvement_report"].report_data,
        },
        "sensitivity_map": None
        if report["sensitivity_map"] is None
        else {
            "id": report["sensitivity_map"].id,
            "prompt_hash": report["sensitivity_map"].prompt_hash,
            "brittleness_score": report["sensitivity_map"].brittleness_score,
            "baseline_score": report["sensitivity_map"].baseline_score,
            "map_data": report["sensitivity_map"].map_data,
        },
    }
