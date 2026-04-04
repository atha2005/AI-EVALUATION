"""Dataset management endpoints — Phase 3 P3-071.

Routes:
  POST   /api/v1/datasets                          — upload a new dataset
  GET    /api/v1/datasets                          — list datasets for org
  GET    /api/v1/datasets/{dataset_id}             — get dataset details
  GET    /api/v1/datasets/{dataset_id}/versions/{version} — get version
  POST   /api/v1/datasets/benchmarks               — register a benchmark
  GET    /api/v1/datasets/benchmarks               — list benchmark links
  GET    /api/v1/datasets/benchmarks/{name}/info   — canonical benchmark info
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from api.deps import get_current_org
from app.datasets.models import (
    BENCHMARK_REGISTRY,
    BenchmarkLinkRequest,
    BenchmarkRecord,
    Dataset,
    DatasetUploadRequest,
    DatasetVersion,
)
from app.datasets.service import DatasetService
from app.models.db_models import Organization
from app.services.rbac import Role, require_org_permission

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/datasets", tags=["datasets"])

# Singleton service instance (stateless in production, replaced by async repo)
_service = DatasetService()


# ---------------------------------------------------------------------------
# Dataset endpoints
# ---------------------------------------------------------------------------


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Upload a CSV or JSONL dataset (creates a new version if name exists)",
)
async def upload_dataset(
    body: DatasetUploadRequest,
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> Dataset:
    try:
        dataset = _service.upload(current_org.id, body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return dataset


@router.get(
    "",
    summary="List all datasets for the current organization",
)
async def list_datasets(
    current_org: Organization = Depends(get_current_org),
) -> list[Dataset]:
    return _service.list_datasets(current_org.id)


# ---------------------------------------------------------------------------
# Benchmark endpoints  (must be defined BEFORE /{dataset_id} to avoid match)
# ---------------------------------------------------------------------------


@router.post(
    "/benchmarks",
    status_code=status.HTTP_201_CREATED,
    summary="Register a known benchmark linked to a dataset version",
)
async def register_benchmark(
    body: BenchmarkLinkRequest,
    current_org: Organization = Depends(get_current_org),
    _: Role = Depends(require_org_permission("run:create")),
) -> BenchmarkRecord:
    try:
        record = _service.register_benchmark(current_org.id, body)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))
    return record


@router.get(
    "/benchmarks",
    summary="List all benchmark registrations for the current organization",
)
async def list_benchmarks(
    current_org: Organization = Depends(get_current_org),
) -> list[BenchmarkRecord]:
    return _service.list_benchmarks(current_org.id)


@router.get(
    "/benchmarks/{benchmark_name}/info",
    summary="Get canonical metadata for a known benchmark",
)
async def get_benchmark_info(
    benchmark_name: str,
    current_org: Organization = Depends(get_current_org),
) -> dict[str, Any]:
    info = _service.get_benchmark_info(benchmark_name)
    if info is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Benchmark '{benchmark_name}' not found. "
            f"Known benchmarks: {list(BENCHMARK_REGISTRY.keys())}",
        )
    return {"benchmark_name": benchmark_name, **info}


# ---------------------------------------------------------------------------
# Per-dataset endpoints  (/{dataset_id} must come AFTER /benchmarks)
# ---------------------------------------------------------------------------


@router.get(
    "/{dataset_id}",
    summary="Get dataset details including all versions",
)
async def get_dataset(
    dataset_id: str,
    current_org: Organization = Depends(get_current_org),
) -> Dataset:
    dataset = _service.get_dataset(current_org.id, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return dataset


@router.get(
    "/{dataset_id}/versions/{version}",
    summary="Get a specific dataset version",
)
async def get_dataset_version(
    dataset_id: str,
    version: int,
    current_org: Organization = Depends(get_current_org),
) -> DatasetVersion:
    ver = _service.get_version(current_org.id, dataset_id, version)
    if ver is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found")
    return ver
