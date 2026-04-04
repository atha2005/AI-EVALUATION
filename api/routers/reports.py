"""PDF compliance report endpoint — Phase 3 P3-066.

Route:
  GET /api/v1/runs/{run_id}/report/pdf
    Returns the compliance PDF for the given run, scoped to the caller's org.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_org
from app.database import get_db
from app.models.db_models import EvalResult, EvalRun, Organization, PolicyDecision
from app.reports.pdf_generator import build_report_context, generate_pdf

logger = logging.getLogger(__name__)

router = APIRouter(tags=["reports"])


@router.get(
    "/api/v1/runs/{run_id}/report/pdf",
    summary="Download PDF compliance report for a run",
    response_class=Response,
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "PDF report bytes",
        },
        404: {"description": "Run not found"},
    },
)
async def get_run_pdf_report(
    run_id: str,
    current_org: Organization = Depends(get_current_org),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Generate and return a PDF compliance report for *run_id*."""
    # Fetch run scoped to org
    result = await db.execute(
        select(EvalRun).where(
            EvalRun.run_id == run_id,
            EvalRun.org_id == current_org.id,
        )
    )
    run: EvalRun | None = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Run '{run_id}' not found",
        )

    # Fetch policy decision (may be absent)
    policy_result = await db.execute(
        select(PolicyDecision).where(
            PolicyDecision.eval_run_id == run.id,
            PolicyDecision.org_id == current_org.id,
        )
    )
    policy_row: PolicyDecision | None = policy_result.scalar_one_or_none()

    # Fetch eval results (limit to 100 for PDF readability)
    results_result = await db.execute(
        select(EvalResult)
        .where(
            EvalResult.eval_run_id == run.id,
            EvalResult.org_id == current_org.id,
        )
        .limit(100)
    )
    eval_results = results_result.scalars().all()

    results_payload: list[dict[str, Any]] = [
        {
            "category": r.category,
            "metric": r.metric,
            "score": r.score,
            "passed": r.passed,
            "reason": r.reason,
        }
        for r in eval_results
    ]

    ctx = build_report_context(
        run_id=run.run_id,
        org_name=current_org.name if hasattr(current_org, "name") else current_org.id,
        model_name=run.model_name,
        domain=run.domain or "general",
        eval_mode=run.eval_mode,
        run_status=run.status,
        created_at=run.created_at.isoformat() if run.created_at else "",
        completed_at=run.completed_at.isoformat() if run.completed_at else None,
        metrics=run.metrics or {},
        policy_passed=policy_row.passed if policy_row else None,
        policy_violations=getattr(policy_row, "violations", 0) if policy_row else 0,
        policy_warnings=getattr(policy_row, "warnings", 0) if policy_row else 0,
        results=results_payload,
    )

    try:
        pdf_bytes = generate_pdf(ctx)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        )

    filename = f"compliance_report_{run_id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
