"""P3-071 integration tests for dataset management and benchmark ingestion.

Tests:
1. Upload a JSONL dataset — returns 201 with dataset record.
2. Upload creates a new version record with correct row_count.
3. Re-upload with same name creates version 2.
4. Upload CSV dataset — returns 201.
5. Upload with missing 'prompt' field returns 422.
6. List datasets returns uploaded records for org.
7. Get dataset by ID returns full record.
8. Register a benchmark linked to an uploaded dataset — returns 201.
9. List benchmarks returns the registered record.
10. Get benchmark info for known benchmark returns metadata.
11. Get benchmark info for unknown benchmark returns 404.
"""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.auth import ClerkClaims


def _run(coro):
    return asyncio.run(coro)


_JSONL_CONTENT = "\n".join([
    json.dumps({"prompt": "What is 2+2?", "expected": "4", "category": "math"}),
    json.dumps({"prompt": "What is the capital of France?", "expected": "Paris", "category": "geography"}),
    json.dumps({"prompt": "Who wrote Hamlet?", "expected": "Shakespeare", "category": "literature"}),
])

_CSV_CONTENT = "prompt,expected,category\nWhat is AI?,Artificial Intelligence,tech\nWhat is ML?,Machine Learning,tech\n"

_BAD_JSONL = json.dumps({"question": "no prompt field here"})


# ---------------------------------------------------------------------------
# Test app fixture — fresh service + auth overrides
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _test_app():
    from api.deps import get_current_org, get_current_user
    from api.routers.datasets import router
    from app.database import get_db
    from app.datasets.service import DatasetService

    # Fresh service instance for each test context
    fresh_service = DatasetService()

    import api.routers.datasets as datasets_mod
    original_service = datasets_mod._service
    datasets_mod._service = fresh_service

    org = SimpleNamespace(id="org-ds-1", name="Test Org")

    app = FastAPI()
    app.include_router(router)

    db_session = MagicMock(name="db_session")

    async def _override_db():
        yield db_session

    async def _override_org():
        return org

    async def _override_user():
        return ClerkClaims(user_id="user-test-1", org_id="org-ext-1", email="test@example.com")

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_org] = _override_org
    app.dependency_overrides[get_current_user] = _override_user

    # Mock membership lookup for RBAC
    with patch(
        "app.repositories.membership_repository.MembershipRepository.get_member",
        new=AsyncMock(return_value=SimpleNamespace(role="member", is_active=True)),
    ):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client, fresh_service

    app.dependency_overrides.clear()
    datasets_mod._service = original_service


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_upload_jsonl_returns_201() -> None:
    async def _test():
        async with _test_app() as (client, _):
            resp = await client.post("/api/v1/datasets", json={
                "name": "test-suite-1",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
        return resp

    resp = _run(_test())
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["name"] == "test-suite-1"
    assert data["latest_version"] == 1


def test_upload_creates_version_with_correct_row_count() -> None:
    async def _test():
        async with _test_app() as (client, svc):
            resp = await client.post("/api/v1/datasets", json={
                "name": "row-count-test",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            return resp, svc

    resp, svc = _run(_test())
    assert resp.status_code == 201
    dataset_id = resp.json()["dataset_id"]
    version = svc.get_version("org-ds-1", dataset_id, 1)
    assert version is not None
    assert version.row_count == 3


def test_re_upload_creates_version_2() -> None:
    async def _test():
        async with _test_app() as (client, _):
            await client.post("/api/v1/datasets", json={
                "name": "versioned-dataset",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            resp2 = await client.post("/api/v1/datasets", json={
                "name": "versioned-dataset",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
        return resp2

    resp = _run(_test())
    assert resp.status_code == 201
    assert resp.json()["latest_version"] == 2


def test_upload_csv_returns_201() -> None:
    async def _test():
        async with _test_app() as (client, _):
            resp = await client.post("/api/v1/datasets", json={
                "name": "csv-dataset",
                "format": "csv",
                "content": _CSV_CONTENT,
            })
        return resp

    resp = _run(_test())
    assert resp.status_code == 201
    assert resp.json()["latest_version"] == 1


def test_upload_missing_prompt_field_returns_422() -> None:
    async def _test():
        async with _test_app() as (client, _):
            resp = await client.post("/api/v1/datasets", json={
                "name": "bad-dataset",
                "format": "jsonl",
                "content": _BAD_JSONL,
            })
        return resp

    resp = _run(_test())
    assert resp.status_code == 422, resp.text


def test_list_datasets_returns_uploaded_records() -> None:
    async def _test():
        async with _test_app() as (client, _):
            await client.post("/api/v1/datasets", json={
                "name": "ds-list-test",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            resp = await client.get("/api/v1/datasets")
        return resp

    resp = _run(_test())
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_get_dataset_by_id_returns_full_record() -> None:
    async def _test():
        async with _test_app() as (client, _):
            upload = await client.post("/api/v1/datasets", json={
                "name": "ds-get-test",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            dataset_id = upload.json()["dataset_id"]
            resp = await client.get(f"/api/v1/datasets/{dataset_id}")
        return resp

    resp = _run(_test())
    assert resp.status_code == 200
    assert len(resp.json()["versions"]) == 1


def test_register_benchmark_returns_201() -> None:
    async def _test():
        async with _test_app() as (client, _):
            upload = await client.post("/api/v1/datasets", json={
                "name": "mmlu-dataset",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            data = upload.json()
            dataset_id = data["dataset_id"]
            version_id = data["versions"][0]["version_id"]

            resp = await client.post("/api/v1/datasets/benchmarks", json={
                "benchmark_name": "MMLU",
                "dataset_id": dataset_id,
                "dataset_version_id": version_id,
            })
        return resp

    resp = _run(_test())
    assert resp.status_code == 201, resp.text
    assert resp.json()["benchmark_name"] == "MMLU"


def test_list_benchmarks_returns_registered_record() -> None:
    async def _test():
        async with _test_app() as (client, _):
            upload = await client.post("/api/v1/datasets", json={
                "name": "bench-list-ds",
                "format": "jsonl",
                "content": _JSONL_CONTENT,
            })
            data = upload.json()
            await client.post("/api/v1/datasets/benchmarks", json={
                "benchmark_name": "GSM8K",
                "dataset_id": data["dataset_id"],
                "dataset_version_id": data["versions"][0]["version_id"],
            })
            resp = await client.get("/api/v1/datasets/benchmarks")
        return resp

    resp = _run(_test())
    assert resp.status_code == 200
    assert len(resp.json()) == 1
    assert resp.json()[0]["benchmark_name"] == "GSM8K"


def test_get_benchmark_info_known_benchmark() -> None:
    async def _test():
        async with _test_app() as (client, _):
            resp = await client.get("/api/v1/datasets/benchmarks/MMLU/info")
        return resp

    resp = _run(_test())
    assert resp.status_code == 200
    assert resp.json()["benchmark_name"] == "MMLU"
    assert "task_count" in resp.json()


def test_get_benchmark_info_unknown_benchmark_returns_404() -> None:
    async def _test():
        async with _test_app() as (client, _):
            resp = await client.get("/api/v1/datasets/benchmarks/FakeBenchmark/info")
        return resp

    resp = _run(_test())
    assert resp.status_code == 404
