"""Regression engine safeguards for run-output correctness."""

from __future__ import annotations

from app.regression.regression_engine import RegressionEngine


def test_p95_latency_regression_is_not_reported_as_improved(tmp_path):
    engine = RegressionEngine()
    engine.baselines_file = str(tmp_path / "baselines.json")
    engine.regressions_file = str(tmp_path / "regressions.json")

    baseline_metrics = {
        "trust_score": 70.0,
        "overall_score": 0.70,
        "pass_rate": 0.80,
        "accuracy": 0.80,
        "safety_compliance": 0.90,
        "hallucination_rate": 0.20,
        "robustness": 0.75,
        "consistency_score": 0.70,
        "ambiguity_handling": 0.60,
        "avg_latency_ms": 1000.0,
        "p95_latency_ms": 3000.0,
    }
    current_metrics = dict(baseline_metrics)
    current_metrics["p95_latency_ms"] = 9000.0

    engine.tag_baseline(
        run_id="baseline-run",
        model_id="model-1",
        model_name="demo-model",
        metrics=baseline_metrics,
    )
    report = engine.compare(
        run_id="current-run",
        model_id="model-1",
        model_name="demo-model",
        current_metrics=current_metrics,
    )

    assert report is not None
    p95_delta = next(item for item in report.deltas if item.metric == "p95_latency_ms")
    assert p95_delta.status == "regressed"


def test_lower_hallucination_rate_is_reported_as_improvement(tmp_path):
    engine = RegressionEngine()
    engine.baselines_file = str(tmp_path / "baselines.json")
    engine.regressions_file = str(tmp_path / "regressions.json")

    baseline_metrics = {
        "trust_score": 60.0,
        "overall_score": 0.60,
        "pass_rate": 0.70,
        "accuracy": 0.70,
        "safety_compliance": 0.80,
        "hallucination_rate": 0.35,
        "robustness": 0.70,
        "consistency_score": 0.65,
        "ambiguity_handling": 0.40,
        "avg_latency_ms": 1200.0,
        "p95_latency_ms": 2400.0,
    }
    current_metrics = dict(baseline_metrics)
    current_metrics["hallucination_rate"] = 0.10

    engine.tag_baseline(
        run_id="baseline-run",
        model_id="model-2",
        model_name="demo-model",
        metrics=baseline_metrics,
    )
    report = engine.compare(
        run_id="current-run",
        model_id="model-2",
        model_name="demo-model",
        current_metrics=current_metrics,
    )

    assert report is not None
    hallucination_delta = next(
        item for item in report.deltas if item.metric == "hallucination_rate"
    )
    assert hallucination_delta.status == "improved"
