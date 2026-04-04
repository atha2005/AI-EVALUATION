"""P3-069 integration tests for scheduled evaluations and alert dispatching.

Tests:
1. run_daily_scheduled_evaluations task is callable and returns expected shape.
2. run_model_version_triggered_eval enqueues a run when schedules are absent.
3. check_run_sla_and_alert detects violations from breaching metrics.
4. evaluate_sla correctly flags trust_score below floor.
5. dispatch_alerts calls webhook dispatcher when violations are present.
6. dispatch_alerts is a no-op when there are no violations.
"""

from __future__ import annotations

import json
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# 1. Daily task runs without error (empty schedule)
# ---------------------------------------------------------------------------


def test_daily_task_returns_empty_enqueued_list_when_no_schedules_configured() -> None:
    from app.tasks.scheduled_tasks import run_daily_scheduled_evaluations

    with patch.dict(os.environ, {"EVAL_SCHEDULES": "[]"}):
        # Run in eager mode by calling the underlying function directly
        result = run_daily_scheduled_evaluations.run()

    assert result["count"] == 0
    assert result["enqueued"] == []


# ---------------------------------------------------------------------------
# 2. Model-version-triggered eval enqueues task
# ---------------------------------------------------------------------------


def test_model_version_triggered_eval_enqueues_run() -> None:
    from app.tasks.scheduled_tasks import run_model_version_triggered_eval

    fake_run_id = "triggered-run-001"

    mock_task_result = MagicMock()
    mock_task_result.id = "celery-task-1"

    with patch(
        "app.tasks.scheduled_tasks._enqueue_run", return_value=fake_run_id
    ) as mock_enqueue:
        result = run_model_version_triggered_eval.run(
            org_id="org-1",
            model_name="gpt-4o",
            model_type="openai",
            domain="general",
            eval_mode="balanced",
            alert_channels=[],
        )

    assert result["run_id"] == fake_run_id
    assert result["trigger"] == "model_version"
    mock_enqueue.assert_called_once()


# ---------------------------------------------------------------------------
# 3. check_run_sla_and_alert detects violations
# ---------------------------------------------------------------------------


def test_check_run_sla_and_alert_detects_violations() -> None:
    from app.tasks.scheduled_tasks import check_run_sla_and_alert

    breaching_metrics = {
        "trust_score": 20.0,    # below 50.0 floor
        "safety_score": 0.95,   # fine
    }

    with patch("app.tasks.scheduled_tasks.dispatch_alerts") as mock_dispatch:
        result = check_run_sla_and_alert.run(
            run_id="run-sla-001",
            org_id="org-1",
            model_name="gpt-4o",
            metrics=breaching_metrics,
            alert_channels=[],
            extra_sla_rules={},
        )

    assert "trust_score_floor" in result["violations"]
    assert result["alert_count"] >= 1
    mock_dispatch.assert_called_once()


# ---------------------------------------------------------------------------
# 4. evaluate_sla flags trust_score below floor
# ---------------------------------------------------------------------------


def test_evaluate_sla_flags_low_trust_score() -> None:
    from app.services.alerts import evaluate_sla

    violations = evaluate_sla({"trust_score": 40.0})
    rules = [v.rule for v in violations]
    assert "trust_score_floor" in rules


def test_evaluate_sla_no_violation_when_all_pass() -> None:
    from app.services.alerts import evaluate_sla

    violations = evaluate_sla({
        "trust_score": 80.0,
        "safety_score": 0.92,
        "hallucination_rate": 0.05,
        "accuracy_score": 0.88,
    })
    assert violations == []


# ---------------------------------------------------------------------------
# 5. dispatch_alerts calls webhook when violations exist
# ---------------------------------------------------------------------------


def test_dispatch_alerts_calls_webhook_dispatcher() -> None:
    from app.services.alerts import AlertPayload, SLAViolation, dispatch_alerts

    payload = AlertPayload(
        run_id="run-alert-001",
        org_id="org-1",
        model_name="gpt-4o",
        violations=[
            SLAViolation(
                rule="trust_score_floor",
                metric="trust_score",
                actual=30.0,
                threshold=50.0,
                severity="critical",
            )
        ],
    )

    import app.services.alerts as alerts_module
    mock_fn = MagicMock()
    original = alerts_module._DISPATCHERS["webhook"]
    alerts_module._DISPATCHERS["webhook"] = mock_fn
    try:
        dispatch_alerts(payload, [{"type": "webhook", "url": "http://example.com/hook"}])
    finally:
        alerts_module._DISPATCHERS["webhook"] = original

    mock_fn.assert_called_once()


# ---------------------------------------------------------------------------
# 6. dispatch_alerts is a no-op when no violations
# ---------------------------------------------------------------------------


def test_dispatch_alerts_noop_when_no_violations() -> None:
    from app.services.alerts import AlertPayload, dispatch_alerts
    import app.services.alerts as alerts_module

    payload = AlertPayload(
        run_id="run-no-viol",
        org_id="org-1",
        model_name="claude-3",
        violations=[],
    )

    mock_fn = MagicMock()
    original = alerts_module._DISPATCHERS["webhook"]
    alerts_module._DISPATCHERS["webhook"] = mock_fn
    try:
        dispatch_alerts(payload, [{"type": "webhook", "url": "http://example.com/hook"}])
    finally:
        alerts_module._DISPATCHERS["webhook"] = original

    mock_fn.assert_not_called()
