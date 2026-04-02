"""Health check endpoints.

Registered under both the legacy path and /api/v1/ so existing clients
continue to work while the frontend migrates.
"""

from fastapi import APIRouter


router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/api/v1/health")
def health_check_v1() -> dict[str, str]:
    return {"status": "ok"}
