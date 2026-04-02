"""P3-006: Phase 2 baseline smoke tests.

These tests verify the current Phase 2 behavior is intact after every Phase 3
task. All external provider calls are stubbed so the suite runs without
network access.

Run with:
    python -m pytest tests/integration/test_phase2_baseline_smoke.py -q
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient, ASGITransport


# ---------------------------------------------------------------------------
# 1. Health endpoint
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_health_endpoint_returns_200():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json().get("status") == "ok"


# ---------------------------------------------------------------------------
# 2. Run endpoint accepts a valid config and returns a run_id
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_run_endpoint_accepts_valid_config():
    """POST /api/evaluate returns a run_id without executing any real provider call."""
    from api.main import app

    payload = {
        "model_type": "groq",
        "model_name": "llama-3.3-70b-versatile",
        "domain": "general",
        "eval_mode": "fast",
    }

    # Patch the sync wrapper so the background task is a no-op.
    with patch("api.main._execute_evaluation_run_sync", return_value=None):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.post("/api/evaluate", json=payload)

    assert response.status_code == 200
    body = response.json()
    assert "run_id" in body, f"Expected run_id in response, got: {body}"
    assert body["status"] == "queued"


# ---------------------------------------------------------------------------
# 3. Evaluation runner returns required keys
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_evaluation_runner_returns_required_keys(fake_adapter, fake_storage_dir):
    """run_evaluation() called directly with fake adapter returns required keys."""
    from app.services import evaluation_runner as er
    from app.core.schemas import EvaluationResult, EvaluatedBy

    fake_result = EvaluationResult(
        test_id="t1",
        category="accuracy",
        metric="accuracy",
        score=1.0,
        passed=True,
        reason="smoke test",
        evaluated_by=EvaluatedBy.HEURISTIC,
    )
    fake_metrics = {
        "run_id": "smoke-run",
        "model_name": "fake-model",
        "trust_score": 90.0,
        "pass_rate": 1.0,
        "timestamp": 0.0,
    }
    mock_decision = MagicMock()
    mock_decision.decision = "APPROVED"
    mock_drift = MagicMock()
    mock_drift.overall_severity = "none"

    with (
        patch.object(er, "_generate_test_cases", new=AsyncMock(return_value=(None, []))),
        patch.object(er, "_evaluate_with_registry", new=AsyncMock(return_value=([fake_result], [{"latency": 5.0}]))),
        patch.object(er, "aggregate_metrics", return_value=fake_metrics),
        patch.object(er, "ModelRegistry"),
        patch.object(er, "_get_or_create_model_record", return_value=MagicMock(model_id="m1")),
        patch.object(er, "RunStore"),
        patch.object(er, "PolicyEngine") as mock_pe,
        patch.object(er, "RegressionEngine") as mock_re,
        patch.object(er, "DriftEngine") as mock_de,
        patch.object(er, "ComplianceReportGenerator") as mock_rg,
    ):
        mock_pe.return_value.evaluate.return_value = mock_decision
        mock_re.return_value.get_baseline.return_value = None
        mock_de.return_value.detect.return_value = mock_drift
        mock_rg.return_value.generate.return_value = {}
        mock_rg.return_value.save_report.return_value = str(fake_storage_dir / "report.json")

        result = await er.run_evaluation(
            {
                "run_id": "smoke-run",
                "model_type": "groq",
                "model_name": "fake-model",
                "domain": "general",
                "eval_mode": "fast",
            },
            adapter_override=fake_adapter,
            storage_path=str(fake_storage_dir),
        )

    for key in ("run_id", "trust_score", "pass_rate", "policy_decision"):
        assert key in result, f"Missing key '{key}' in run_evaluation result"

    assert result["run_id"] == "smoke-run"
    assert result["policy_decision"] == "APPROVED"


# ---------------------------------------------------------------------------
# 4. JSON storage writes are isolated to fake_storage_dir
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_json_storage_writes_are_isolated(fake_adapter, fake_storage_dir):
    """run_evaluation writes run data to fake_storage_dir, not real storage/."""
    import json
    from app.services import evaluation_runner as er
    from app.core.schemas import EvaluationResult, EvaluatedBy
    from app.registry.run_store import RunStore

    fake_result = EvaluationResult(
        test_id="t1",
        category="accuracy",
        metric="accuracy",
        score=1.0,
        passed=True,
        reason="isolation test",
        evaluated_by=EvaluatedBy.HEURISTIC,
    )
    fake_metrics = {
        "run_id": "iso-run",
        "model_name": "fake-model",
        "trust_score": 80.0,
        "pass_rate": 1.0,
        "timestamp": 0.0,
    }
    mock_decision = MagicMock()
    mock_decision.decision = "APPROVED"
    mock_drift = MagicMock()
    mock_drift.overall_severity = "none"

    # Use real RunStore and ModelRegistry pointing at fake_storage_dir.
    with (
        patch.object(er, "_generate_test_cases", new=AsyncMock(return_value=(None, []))),
        patch.object(er, "_evaluate_with_registry", new=AsyncMock(return_value=([fake_result], [{"latency": 5.0}]))),
        patch.object(er, "aggregate_metrics", return_value=fake_metrics),
        patch.object(er, "PolicyEngine") as mock_pe,
        patch.object(er, "RegressionEngine") as mock_re,
        patch.object(er, "DriftEngine") as mock_de,
        patch.object(er, "ComplianceReportGenerator") as mock_rg,
    ):
        mock_pe.return_value.evaluate.return_value = mock_decision
        mock_re.return_value.get_baseline.return_value = None
        mock_de.return_value.detect.return_value = mock_drift
        mock_rg.return_value.generate.return_value = {}
        mock_rg.return_value.save_report.return_value = str(fake_storage_dir / "report.json")

        await er.run_evaluation(
            {
                "run_id": "iso-run",
                "model_type": "groq",
                "model_name": "fake-model",
                "domain": "general",
                "eval_mode": "fast",
            },
            adapter_override=fake_adapter,
            storage_path=str(fake_storage_dir),
        )

    runs_file = fake_storage_dir / "runs.json"
    assert runs_file.exists(), "runs.json was not written to fake_storage_dir"
    data = json.loads(runs_file.read_text())
    run_ids = [r.get("run_id") for r in data]
    assert "iso-run" in run_ids, f"iso-run not found in {runs_file}: {run_ids}"


# ---------------------------------------------------------------------------
# 5. Leaderboard endpoint returns a list
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_leaderboard_endpoint_returns_list():
    from api.main import app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/leaderboard")
    assert response.status_code == 200
    body = response.json()
    # Leaderboard returns a dict with a "rankings" list or similar — just
    # confirm it's a dict (non-empty or empty is both valid).
    assert isinstance(body, (dict, list))
