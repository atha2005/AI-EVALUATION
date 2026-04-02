"""P3-003: Unit tests for the shared evaluation runner service."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.adapters.base import BaseAdapter, ModelResponse


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _FakeAdapter(BaseAdapter):
    """Minimal in-memory adapter that returns a canned response."""

    def __init__(self, text: str = "fake response"):
        self._text = text

    async def call(self, prompt: str, system_prompt=None, max_tokens: int = 1024, temperature: float = 0.7) -> ModelResponse:
        return ModelResponse(text=self._text, latency_ms=10.0)

    def model_name(self) -> str:
        return "fake-model"


def _make_fake_result(passed: bool = True):
    from app.core.schemas import EvaluationResult, EvaluatedBy
    return EvaluationResult(
        test_id="t1",
        category="accuracy",
        metric="accuracy",
        score=1.0 if passed else 0.0,
        passed=passed,
        reason="fake reason",
        evaluated_by=EvaluatedBy.HEURISTIC,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_run_evaluation_is_importable():
    from app.services.evaluation_runner import run_evaluation
    assert callable(run_evaluation)


def test_evaluation_runner_module_constants():
    from app.services.evaluation_runner import PROVIDER_CONFIG, CATEGORY_MAP, REQUIRES_USER_KEY
    assert "groq" in PROVIDER_CONFIG
    assert "openai" in PROVIDER_CONFIG
    assert "accuracy" in CATEGORY_MAP
    assert "huggingface" in REQUIRES_USER_KEY


@pytest.mark.asyncio
async def test_run_evaluation_returns_required_keys(tmp_path):
    """run_evaluation returns a dict with all required keys when all external
    calls are mocked."""
    from app.services import evaluation_runner as er

    fake_adapter = _FakeAdapter()
    fake_result = _make_fake_result(passed=True)

    fake_metrics = {
        "run_id": "test-run-id",
        "model_name": "fake-model",
        "trust_score": 85.0,
        "pass_rate": 1.0,
        "timestamp": 0.0,
    }

    mock_decision = MagicMock()
    mock_decision.decision = "APPROVED"

    mock_drift = MagicMock()
    mock_drift.overall_severity = "none"

    with (
        patch.object(er, "_generate_test_cases", new=AsyncMock(return_value=(None, []))),
        patch.object(er, "_evaluate_with_registry", new=AsyncMock(return_value=([fake_result], [{"latency": 10.0}]))),
        patch.object(er, "aggregate_metrics", return_value=fake_metrics),
        patch.object(er, "ModelRegistry"),
        patch.object(er, "_get_or_create_model_record", return_value=MagicMock(model_id="m1")),
        patch.object(er, "RunStore"),
        patch.object(er, "PolicyEngine") as mock_pe_cls,
        patch.object(er, "RegressionEngine") as mock_re_cls,
        patch.object(er, "DriftEngine") as mock_de_cls,
        patch.object(er, "ComplianceReportGenerator") as mock_rg_cls,
    ):
        mock_pe_cls.return_value.evaluate.return_value = mock_decision
        mock_re_cls.return_value.get_baseline.return_value = None
        mock_de_cls.return_value.detect.return_value = mock_drift
        mock_rg_cls.return_value.generate.return_value = {}
        mock_rg_cls.return_value.save_report.return_value = "storage/report.json"

        result = await er.run_evaluation(
            {
                "run_id": "test-run-id",
                "model_type": "groq",
                "model_name": "fake-model",
                "domain": "general",
                "eval_mode": "fast",
            },
            adapter_override=fake_adapter,
            storage_path=str(tmp_path),
        )

    required_keys = {"run_id", "model_name", "trust_score", "pass_rate", "metrics", "policy_decision", "regression_status", "drift_severity", "results"}
    assert required_keys.issubset(result.keys()), f"Missing keys: {required_keys - result.keys()}"
    assert result["run_id"] == "test-run-id"
    assert result["policy_decision"] == "APPROVED"
    assert result["regression_status"] == "BASELINE_SET"


@pytest.mark.asyncio
async def test_run_evaluation_surfaces_adapter_error(tmp_path):
    """When the adapter raises, run_evaluation should propagate a clear error."""
    from app.services import evaluation_runner as er

    class _ErrorAdapter(BaseAdapter):
        async def call(self, prompt, system_prompt=None, max_tokens=1024, temperature=0.7):
            raise RuntimeError("adapter exploded")

        def model_name(self):
            return "error-model"

    with (
        patch.object(er, "_generate_test_cases", new=AsyncMock(return_value=(None, [MagicMock(id="t1", prompt="hi", category="accuracy", risk_level="low")]))),
        patch.object(er, "ModelRegistry"),
        patch.object(er, "_get_or_create_model_record", return_value=MagicMock(model_id="m1")),
        patch.object(er, "RunStore"),
    ):
        with pytest.raises(Exception):
            await er.run_evaluation(
                {
                    "run_id": "err-run",
                    "model_type": "groq",
                    "model_name": "error-model",
                    "domain": "general",
                    "eval_mode": "fast",
                },
                adapter_override=_ErrorAdapter(),
                storage_path=str(tmp_path),
            )
