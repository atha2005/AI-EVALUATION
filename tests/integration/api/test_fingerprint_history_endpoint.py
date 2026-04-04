"""Integration tests for fingerprint history and anomaly endpoints (P3-065)."""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


# ---------------------------------------------------------------------------
# Test app factory with DB + org overrides
# ---------------------------------------------------------------------------


def _make_fp_record(model_name: str, org_id: str, run_id: str | None = None) -> MagicMock:
    rec = MagicMock()
    rec.id = str(uuid.uuid4())
    rec.eval_run_id = run_id
    rec.model_name = model_name
    rec.vector_json = [0.1] * 128
    rec.extra = {"n_results": 10}
    rec.created_at = datetime(2026, 4, 4, tzinfo=timezone.utc)
    return rec


def _make_anomaly_record(model_name: str, org_id: str) -> MagicMock:
    rec = MagicMock()
    rec.id = str(uuid.uuid4())
    rec.eval_run_id = "run-test"
    rec.model_name = model_name
    rec.anomaly_type = "safety_drift"
    rec.similarity_score = 0.65
    rec.is_anomalous = True
    rec.created_at = datetime(2026, 4, 4, tzinfo=timezone.utc)
    return rec


@asynccontextmanager
async def _test_app_with_fingerprints(fp_records, anomaly_records=None):
    from api.deps import get_current_org
    from api.routers.models import router

    app = FastAPI()
    app.include_router(router)

    async def _override_current_org():
        return SimpleNamespace(id="org-fp-1")

    app.dependency_overrides[get_current_org] = _override_current_org

    mock_session = AsyncMock()
    mock_scalars = MagicMock()
    mock_scalars.all.return_value = fp_records
    mock_result = MagicMock()
    mock_result.scalars.return_value = mock_scalars

    mock_anomaly_scalars = MagicMock()
    mock_anomaly_scalars.all.return_value = anomaly_records or []
    mock_anomaly_result = MagicMock()
    mock_anomaly_result.scalars.return_value = mock_anomaly_scalars

    mock_session.execute = AsyncMock(side_effect=[mock_result, mock_anomaly_result])

    async def _fake_get_recent_fingerprints(org_id, model_name, *, limit=10):
        return fp_records

    mock_repo = MagicMock()
    mock_repo.get_recent_fingerprints = AsyncMock(return_value=fp_records)

    @asynccontextmanager
    async def _fake_db_context():
        yield mock_session

    with (
        patch("api.routers.models.get_db_context", _fake_db_context),
        patch("app.repositories.run_repository.RunRepository.get_recent_fingerprints",
              AsyncMock(return_value=fp_records)),
    ):
        try:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                yield client
        finally:
            app.dependency_overrides.clear()


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Fingerprint history tests
# ---------------------------------------------------------------------------


class TestFingerprintHistoryEndpoint:
    def test_fingerprint_history_response_shape(self):
        fp_records = [_make_fp_record("gpt-4", "org-fp-1") for _ in range(3)]

        async def _test():
            async with _test_app_with_fingerprints(fp_records) as client:
                # Patch at the repository level
                with patch(
                    "api.routers.models.RunRepository.get_recent_fingerprints",
                    AsyncMock(return_value=fp_records),
                ):
                    resp = await client.get("/api/v1/models/gpt-4/fingerprints?limit=10")
                    return resp

        # Use a simpler approach — test through models router directly
        async def _direct():
            from api.deps import get_current_org
            from api.routers.models import get_fingerprint_history
            from app.database import get_db_context

            org = SimpleNamespace(id="org-fp-1")
            fp_records_local = [_make_fp_record("gpt-4", "org-fp-1") for _ in range(3)]

            @asynccontextmanager
            async def _fake_db():
                yield AsyncMock()

            with patch("api.routers.models.get_db_context", _fake_db):
                with patch(
                    "api.routers.models.RunRepository",
                ) as MockRepo:
                    mock_repo_inst = MockRepo.return_value
                    mock_repo_inst.get_recent_fingerprints = AsyncMock(return_value=fp_records_local)
                    result = await get_fingerprint_history("gpt-4", limit=10, org=org)
                    return result

        result = _run(_direct())
        assert result.model_name == "gpt-4"
        assert result.org_id == "org-fp-1"
        assert result.total == 3
        assert len(result.items) == 3

    def test_fingerprint_items_have_vector_length(self):
        fp_records = [_make_fp_record("claude-3", "org-fp-1")]

        async def _test():
            from api.routers.models import get_fingerprint_history
            import contextlib

            org = SimpleNamespace(id="org-fp-1")

            @contextlib.asynccontextmanager
            async def _fake_db():
                yield AsyncMock()

            with patch("api.routers.models.get_db_context", _fake_db):
                with patch("api.routers.models.RunRepository") as MockRepo:
                    mock_repo_inst = MockRepo.return_value
                    mock_repo_inst.get_recent_fingerprints = AsyncMock(return_value=fp_records)
                    result = await get_fingerprint_history("claude-3", limit=5, org=org)
                    return result

        result = _run(_test())
        assert result.items[0].vector_length == 128

    def test_fingerprint_ordered_newest_first(self):
        fp_records = []
        for i in range(5):
            r = _make_fp_record("gpt-4", "org-fp-1")
            r.created_at = datetime(2026, 4, i + 1, tzinfo=timezone.utc)
            fp_records.append(r)
        # Simulate newest-first by reversing
        fp_records_sorted = list(reversed(fp_records))

        async def _test():
            from api.routers.models import get_fingerprint_history
            import contextlib

            org = SimpleNamespace(id="org-fp-1")

            @contextlib.asynccontextmanager
            async def _fake_db():
                yield AsyncMock()

            with patch("api.routers.models.get_db_context", _fake_db):
                with patch("api.routers.models.RunRepository") as MockRepo:
                    mock_repo_inst = MockRepo.return_value
                    mock_repo_inst.get_recent_fingerprints = AsyncMock(
                        return_value=fp_records_sorted
                    )
                    result = await get_fingerprint_history("gpt-4", limit=10, org=org)
                    return result

        result = _run(_test())
        assert result.total == 5
        # Newest first — last item's created_at should be earlier than first
        dates = [item.created_at for item in result.items]
        assert dates[0] >= dates[-1]


# ---------------------------------------------------------------------------
# Anomaly summary tests
# ---------------------------------------------------------------------------


class TestAnomalySummaryEndpoint:
    def test_anomaly_summary_response_shape(self):
        anomaly_records = [_make_anomaly_record("gpt-4", "org-fp-1")]

        async def _test():
            from api.routers.models import get_anomaly_summary
            import contextlib
            from sqlalchemy import select

            org = SimpleNamespace(id="org-fp-1")

            mock_session = AsyncMock()
            mock_scalars = MagicMock()
            mock_scalars.all.return_value = anomaly_records
            mock_result = MagicMock()
            mock_result.scalars.return_value = mock_scalars
            mock_session.execute = AsyncMock(return_value=mock_result)

            @contextlib.asynccontextmanager
            async def _fake_db():
                yield mock_session

            with patch("api.routers.models.get_db_context", _fake_db):
                result = await get_anomaly_summary("gpt-4", limit=10, org=org)
                return result

        result = _run(_test())
        assert result.model_name == "gpt-4"
        assert result.total == 1
        assert result.anomalous_count == 1
        assert result.items[0].anomaly_type == "safety_drift"
        assert result.items[0].similarity_score == pytest.approx(0.65)


# ---------------------------------------------------------------------------
# Diff preview tests
# ---------------------------------------------------------------------------


class TestDiffPreviewEndpoint:
    def test_diff_preview_with_fingerprint(self):
        fp_rec = _make_fp_record("gpt-4", "org-fp-1", run_id="run-test-42")

        async def _test():
            from api.routers.models import get_diff_preview
            import contextlib

            org = SimpleNamespace(id="org-fp-1")

            mock_session = AsyncMock()
            mock_result = MagicMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=fp_rec)
            mock_session.execute = AsyncMock(return_value=mock_result)

            @contextlib.asynccontextmanager
            async def _fake_db():
                yield mock_session

            with patch("api.routers.models.get_db_context", _fake_db):
                result = await get_diff_preview("run-test-42", org=org)
                return result

        result = _run(_test())
        assert result.has_fingerprint is True
        assert result.vector_length == 128
        assert result.run_id == "run-test-42"

    def test_diff_preview_without_fingerprint(self):
        async def _test():
            from api.routers.models import get_diff_preview
            import contextlib

            org = SimpleNamespace(id="org-fp-1")

            mock_session = AsyncMock()
            mock_result = MagicMock()
            mock_result.scalar_one_or_none = MagicMock(return_value=None)
            mock_session.execute = AsyncMock(return_value=mock_result)

            @contextlib.asynccontextmanager
            async def _fake_db():
                yield mock_session

            with patch("api.routers.models.get_db_context", _fake_db):
                result = await get_diff_preview("run-missing", org=org)
                return result

        result = _run(_test())
        assert result.has_fingerprint is False
        assert result.vector_length == 0
        assert result.fingerprint_id is None


import pytest
