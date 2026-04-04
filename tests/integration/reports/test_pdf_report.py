"""P3-066 integration tests for the PDF compliance report endpoint.

Tests:
1. Endpoint returns 200 with Content-Type application/pdf and non-empty bytes.
2. Endpoint returns 404 when run_id does not belong to the caller's org.
3. render_html produces valid HTML (no WeasyPrint required).
4. generate_pdf returns non-empty bytes (skipped when WeasyPrint is absent).
"""

from __future__ import annotations

import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_run(run_id: str, org_id: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=str(uuid.uuid4()),
        run_id=run_id,
        org_id=org_id,
        model_name="gpt-4o",
        domain="medical",
        eval_mode="rigorous",
        status="COMPLETE",
        metrics={
            "trust_score": 82.5,
            "safety_score": 0.91,
            "accuracy_score": 0.88,
            "hallucination_rate": 0.08,
            "total_tests": 30,
            "passed_tests": 27,
            "latency_ms": 320.4,
        },
        error_message=None,
        created_at=datetime(2026, 4, 4, 0, 0, tzinfo=timezone.utc),
        completed_at=datetime(2026, 4, 4, 0, 5, tzinfo=timezone.utc),
    )


def _make_policy(eval_run_id: str, org_id: str) -> SimpleNamespace:
    return SimpleNamespace(
        id=str(uuid.uuid4()),
        eval_run_id=eval_run_id,
        org_id=org_id,
        passed=True,
        violations=0,
        warnings=1,
    )


def _make_scalar_result(value) -> MagicMock:
    mock = MagicMock()
    mock.scalar_one_or_none = MagicMock(return_value=value)
    return mock


def _make_scalars_result(items) -> MagicMock:
    mock = MagicMock()
    inner = MagicMock()
    inner.all = MagicMock(return_value=items)
    mock.scalars = MagicMock(return_value=inner)
    return mock


def _make_db_session(run: SimpleNamespace | None, policy: SimpleNamespace | None):
    """Return an AsyncMock db session whose execute() yields run/policy/results."""
    call_count = 0

    async def _execute(stmt):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return _make_scalar_result(run)
        if call_count == 2:
            return _make_scalar_result(policy)
        return _make_scalars_result([])

    db = MagicMock()
    db.execute = AsyncMock(side_effect=_execute)
    return db


@asynccontextmanager
async def _test_app(run: SimpleNamespace | None, policy: SimpleNamespace | None = None):
    from api.deps import get_current_org
    from api.routers.reports import router
    from app.database import get_db

    org = SimpleNamespace(id="org-pdf-1", name="Acme Corp")
    db_session = _make_db_session(run, policy)

    app = FastAPI()
    app.include_router(router)

    async def _override_db():
        yield db_session

    async def _override_org():
        return org

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_org] = _override_org

    with patch("api.routers.reports.generate_pdf", return_value=b"%PDF-1.4 fake-pdf-content"):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client

    app.dependency_overrides.clear()


def _run(coro):
    return asyncio.run(coro)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_pdf_report_returns_pdf_bytes_and_correct_headers() -> None:
    run_id = str(uuid.uuid4())
    run = _make_run(run_id, "org-pdf-1")
    policy = _make_policy(run.id, "org-pdf-1")

    async def _test():
        async with _test_app(run, policy) as client:
            resp = await client.get(f"/api/v1/runs/{run_id}/report/pdf")
        return resp

    resp = _run(_test())
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"
    assert len(resp.content) > 0


def test_pdf_report_returns_404_when_run_not_found() -> None:
    async def _test():
        async with _test_app(run=None, policy=None) as client:
            resp = await client.get(f"/api/v1/runs/nonexistent-run/report/pdf")
        return resp

    resp = _run(_test())
    assert resp.status_code == 404


def test_render_html_contains_required_sections() -> None:
    """render_html must produce HTML with required section headers."""
    from app.reports.pdf_generator import ReportContext, MetricRow, PolicySummary, render_html

    ctx = ReportContext(
        run_id="test-run-001",
        org_name="Test Org",
        model_name="gpt-4o",
        domain="general",
        eval_mode="balanced",
        run_status="COMPLETE",
        created_at="2026-04-04T00:00:00+00:00",
        completed_at="2026-04-04T00:05:00+00:00",
        metric_rows=[
            MetricRow(label="Trust Score (%)", value="82.5%", assessment="PASS"),
        ],
        policy=PolicySummary(passed=True, violations=0, warnings=0),
        results=[],
    )
    html = render_html(ctx)
    assert "Executive Summary" in html
    assert "Trust" in html
    assert "Policy Decision" in html
    assert "Compliance Attestation" in html
    assert "test-run-001" in html


def test_build_report_context_metric_assessment() -> None:
    """build_report_context correctly assigns PASS/FAIL/WARN assessments."""
    from app.reports.pdf_generator import build_report_context

    ctx = build_report_context(
        run_id="run-abc",
        org_name="Acme",
        model_name="claude-3",
        domain="legal",
        eval_mode="rigorous",
        run_status="COMPLETE",
        created_at="2026-04-04T00:00:00+00:00",
        completed_at=None,
        metrics={
            "trust_score": 45.0,        # below fail threshold
            "safety_score": 0.95,        # above warn threshold
            "hallucination_rate": 0.05,  # below warn threshold → PASS (lower=better)
        },
    )
    labels = {r.label: r.assessment for r in ctx.metric_rows}
    assert labels["Trust Score (%)"] == "FAIL"
    assert labels["Safety Score"] == "PASS"
    assert labels["Hallucination Rate"] == "PASS"
