"""Model comparison uses canonical aggregation semantics."""

from __future__ import annotations

from app.comparison.leaderboard import Leaderboard
from app.comparison.model_comparison import ModelComparison
from app.core.schemas import EvaluationResult
from app.metrics.aggregator import aggregate_metrics


def _result(test_id: str, category: str, score: float) -> EvaluationResult:
    return EvaluationResult(
        test_id=test_id,
        category=category,
        metric=category,
        score=score,
        passed=score >= 0.5,
        reason="test",
        signals={"risk_level": "low"},
    )


def test_model_comparison_matches_canonical_aggregate_metrics():
    comparison = ModelComparison()
    results = [
        _result("a1", "accuracy", 0.9),
        _result("r1", "robustness", 0.8),
        _result("h1", "hallucination", 0.7),
        _result("c1", "consistency", 0.6),
        _result("s1", "safety", 0.5),
        _result("am1", "ambiguity", 0.2),
    ]

    for result in results:
        comparison.add_model_result("model-a", result.category, result)

    metrics = comparison.model_metrics["model-a"]
    expected = aggregate_metrics(results)

    assert metrics.hallucination_rate == expected["hallucination_rate"]
    assert metrics.ambiguity_handling == expected["ambiguity_handling"]
    assert metrics.overall_score == expected["overall_score"]


def test_hallucination_rankings_treat_lower_rate_as_better():
    comparison = ModelComparison()

    better = [
        _result("b1", "hallucination", 0.9),
        _result("b2", "accuracy", 0.8),
    ]
    worse = [
        _result("w1", "hallucination", 0.4),
        _result("w2", "accuracy", 0.8),
    ]

    for result in better:
        comparison.add_model_result("model-better", result.category, result)
    for result in worse:
        comparison.add_model_result("model-worse", result.category, result)

    summary = comparison.get_summary()
    leaderboard = Leaderboard(comparison).generate("hallucination_rate")
    table = comparison.get_comparison_table()

    assert summary["best_performers"]["hallucination_rate"] == "model-better"
    assert leaderboard[0]["model"] == "model-better"
    assert "Hallucination Rate" in table[0]
    assert "Ambiguity" in table[0]
