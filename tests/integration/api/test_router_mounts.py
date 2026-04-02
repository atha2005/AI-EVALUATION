"""P3-004: Integration tests for versioned FastAPI router layout."""

import pytest
from httpx import AsyncClient, ASGITransport


@pytest.mark.asyncio
async def test_health_endpoint_reachable():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_v1_health_endpoint_reachable():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/health")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_v1_runs_endpoint_mounted():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/runs")
        assert response.status_code in (200, 422, 401)  # mounted, not 404


@pytest.mark.asyncio
async def test_legacy_runs_endpoint_still_reachable():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/runs")
        assert response.status_code == 200


@pytest.mark.asyncio
async def test_openapi_lists_v1_routes():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/openapi.json")
        assert response.status_code == 200
        paths = response.json().get("paths", {})
        v1_paths = [p for p in paths if p.startswith("/api/v1/")]
        assert len(v1_paths) > 0, f"No /api/v1/ paths found. All paths: {list(paths.keys())}"
