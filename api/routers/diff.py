"""Model diff router – P3-064.

Provides a protected v1 endpoint for comparing two evaluation runs.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from api.deps import get_current_org
from app.behavioral.model_diff import ModelDiffVisualizer
from app.behavioral.models import ModelDiff
from app.models.db_models import Organization

router = APIRouter(prefix="/api/v1", tags=["diff"])


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------


class DiffRequest(BaseModel):
    baseline_run_id: str
    current_run_id: str
    baseline_model: str = ""
    current_model: str = ""
    # Inline result sets for stateless comparison (optional if run IDs are
    # resolved server-side; required for the integration test path).
    baseline_results: list[dict[str, Any]] = []
    current_results: list[dict[str, Any]] = []
    # Optional pre-computed fingerprint vectors
    baseline_fingerprint: list[float] | None = None
    current_fingerprint: list[float] | None = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/runs/diff", response_model=ModelDiff)
async def compare_runs(
    body: DiffRequest,
    org: Organization = Depends(get_current_org),
) -> ModelDiff:
    """Compare two evaluation runs and return a ModelDiff.

    For the MVP, result sets are passed inline in the request body.
    A future version will resolve them from the database using run IDs.
    """
    if not body.baseline_results and not body.current_results:
        raise HTTPException(
            status_code=422,
            detail="At least one of baseline_results or current_results must be provided",
        )

    visualizer = ModelDiffVisualizer()
    diff = visualizer.compare(
        org_id=org.id,
        baseline_run_id=body.baseline_run_id,
        current_run_id=body.current_run_id,
        baseline_model=body.baseline_model,
        current_model=body.current_model,
        baseline_results=body.baseline_results,
        current_results=body.current_results,
        baseline_fingerprint=body.baseline_fingerprint,
        current_fingerprint=body.current_fingerprint,
    )
    return diff
