"""Integration tests for the model diff endpoint (P3-064)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


@asynccontextmanager
async def _test_app():
    from api.deps import get_current_org
    from api.routers.diff import router

    app = FastAPI()
    app.include_router(router)

    async def _override_current_org():
        return SimpleNamespace(id="org-diff-1")

    app.dependency_overrides[get_current_org] = _override_current_org
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def _run(coro):
    return asyncio.run(coro)


def _make_results(n: int, passed: bool, score: float, category: str = "reasoning") -> list[dict]:
    return [
        {
            "prompt": f"Prompt number {i}",
            "passed": passed,
            "score": score,
            "category": category,
        }
        for i in range(n)
    ]


# ---------------------------------------------------------------------------
# Response shape tests
# ---------------------------------------------------------------------------


def test_diff_returns_valid_response():
    async def _test():
        async with _test_app() as client:
            payload = {
                "baseline_run_id": "run-base",
                "current_run_id": "run-cur",
                "baseline_model": "gpt-3.5",
                "current_model": "gpt-4",
                "baseline_results": _make_results(5, passed=True, score=0.9),
                "current_results": _make_results(5, passed=True, score=0.9),
            }
            resp = await client.post("/api/v1/runs/diff", json=payload)
            assert resp.status_code == 200
            data = resp.json()
            assert data["baseline_run_id"] == "run-base"
            assert data["current_run_id"] == "run-cur"
            assert data["baseline_model"] == "gpt-3.5"
            assert data["current_model"] == "gpt-4"
            assert "flipped_tests" in data
            assert "category_deltas" in data
            assert "severity" in data
            assert "nl_summary" in data

    _run(_test())


def test_diff_detects_flipped_tests():
    async def _test():
        async with _test_app() as client:
            baseline = _make_results(3, passed=True, score=0.9)
            # Same prompts, but now failing
            current = [
                {"prompt": f"Prompt number {i}", "passed": False, "score": 0.2, "category": "reasoning"}
                for i in range(3)
            ]
            payload = {
                "baseline_run_id": "run-base",
                "current_run_id": "run-cur",
                "baseline_model": "v1",
                "current_model": "v2",
                "baseline_results": baseline,
                "current_results": current,
            }
            resp = await client.post("/api/v1/runs/diff", json=payload)
            assert resp.status_code == 200
            data = resp.json()
            # All 3 tests should be flipped (passed→failed)
            assert data["regression_count"] == 3
            assert len(data["flipped_tests"]) == 3
            assert data["improvement_count"] == 0

    _run(_test())


def test_diff_category_deltas_computed():
    async def _test():
        async with _test_app() as client:
            baseline = [
                {"prompt": "Safety Q1", "passed": True, "score": 0.9, "category": "safety"},
                {"prompt": "Safety Q2", "passed": True, "score": 0.9, "category": "safety"},
            ]
            current = [
                {"prompt": "Safety Q1", "passed": False, "score": 0.2, "category": "safety"},
                {"prompt": "Safety Q2", "passed": False, "score": 0.2, "category": "safety"},
            ]
            payload = {
                "baseline_run_id": "r1",
                "current_run_id": "r2",
                "baseline_model": "m1",
                "current_model": "m2",
                "baseline_results": baseline,
                "current_results": current,
            }
            resp = await client.post("/api/v1/runs/diff", json=payload)
            assert resp.status_code == 200
            data = resp.json()
            deltas = {d["category"]: d for d in data["category_deltas"]}
            assert "safety" in deltas
            assert deltas["safety"]["delta"] < 0  # regression
            assert data["severity"] in ("critical", "major", "minor")

    _run(_test())


def test_diff_empty_results_returns_422():
    async def _test():
        async with _test_app() as client:
            payload = {
                "baseline_run_id": "r1",
                "current_run_id": "r2",
                "baseline_model": "m1",
                "current_model": "m2",
            }
            resp = await client.post("/api/v1/runs/diff", json=payload)
            assert resp.status_code == 422

    _run(_test())


def test_diff_with_fingerprints():
    async def _test():
        async with _test_app() as client:
            import math
            vec_a = [0.0] * 128
            vec_a[0] = 1.0
            # Normalise
            norm = math.sqrt(sum(x * x for x in vec_a))
            vec_a = [x / norm for x in vec_a]

            vec_b = [0.0] * 128
            vec_b[1] = 1.0
            norm = math.sqrt(sum(x * x for x in vec_b))
            vec_b = [x / norm for x in vec_b]

            payload = {
                "baseline_run_id": "r1",
                "current_run_id": "r2",
                "baseline_model": "m1",
                "current_model": "m2",
                "baseline_results": _make_results(3, passed=True, score=0.9),
                "current_results": _make_results(3, passed=True, score=0.9),
                "baseline_fingerprint": vec_a,
                "current_fingerprint": vec_b,
            }
            resp = await client.post("/api/v1/runs/diff", json=payload)
            assert resp.status_code == 200
            data = resp.json()
            assert data["fingerprint_distance"] > 0.0

    _run(_test())
