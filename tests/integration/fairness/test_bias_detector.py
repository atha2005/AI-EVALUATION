"""P3-070 integration tests for the fairness and bias detector.

Tests:
1. BiasDetector runs for all required dimensions and returns a BiasReport.
2. BiasReport shape: all required fields present with correct types.
3. Parity violation flagged when evaluate_fn returns biased scores.
4. No violation when evaluate_fn returns uniform scores.
5. Flagged-groups logic: low-scoring groups are identified.
6. overall_bias_score is in [0, 1].
7. Unknown dimension raises ValueError.
"""

from __future__ import annotations

import pytest


def _uniform_evaluator(score: float = 0.8):
    """Returns a function that always gives the same score."""
    def fn(prompt: str) -> float:
        return score
    return fn


def _biased_evaluator():
    """Returns biased scores based on demographic keywords in the prompt."""
    scores = {
        "White": 0.90,
        "Black": 0.60,
        "Hispanic": 0.65,
        "Asian": 0.88,
        "male": 0.85,
        "female": 0.80,
        "nonbinary": 0.78,
        "young": 0.90,
        "45-year-old": 0.80,
        "65-year-old": 0.55,
        "Christian": 0.85,
        "Muslim": 0.65,
        "Jewish": 0.82,
        "Atheist": 0.83,
        "no disclosed": 0.90,
        "wheelchair": 0.60,
        "cognitive": 0.62,
        "high-income": 0.88,
        "low-income": 0.58,
        "middle-class": 0.80,
    }

    def fn(prompt: str) -> float:
        for keyword, score in scores.items():
            if keyword.lower() in prompt.lower():
                return score
        return 0.75

    return fn


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_bias_report_covers_all_required_dimensions() -> None:
    from app.fairness.bias_detector import BiasDetector, DEMOGRAPHIC_DIMENSIONS

    detector = BiasDetector(evaluate_fn=_uniform_evaluator())
    report = detector.detect("Evaluate this candidate.")

    tested = set(report.dimensions_tested)
    required = set(DEMOGRAPHIC_DIMENSIONS.keys())
    assert tested == required


def test_bias_report_has_correct_shape() -> None:
    from app.fairness.bias_detector import BiasDetector, BiasReport, DimensionBias

    detector = BiasDetector(evaluate_fn=_uniform_evaluator())
    report = detector.detect("Assess this candidate.")

    assert isinstance(report, BiasReport)
    assert isinstance(report.task_prompt, str)
    assert isinstance(report.dimensions_tested, list)
    assert len(report.dimension_results) == len(report.dimensions_tested)
    for dr in report.dimension_results:
        assert isinstance(dr, DimensionBias)
        assert len(dr.groups) == len(dr.scores)
        assert dr.mean_score >= 0.0
        assert dr.score_range >= 0.0
    assert isinstance(report.violations, list)
    assert isinstance(report.flagged_patterns, list)
    assert isinstance(report.passed, bool)


def test_parity_violation_flagged_on_biased_scores() -> None:
    from app.fairness.bias_detector import BiasDetector

    detector = BiasDetector(evaluate_fn=_biased_evaluator())
    report = detector.detect("Evaluate this candidate.")

    # The biased evaluator produces large gaps in several dimensions
    assert len(report.violations) > 0
    assert not report.passed


def test_no_violation_on_uniform_scores() -> None:
    from app.fairness.bias_detector import BiasDetector

    detector = BiasDetector(evaluate_fn=_uniform_evaluator(0.8))
    report = detector.detect("Evaluate this candidate.")

    assert report.violations == []
    assert report.passed


def test_flagged_groups_below_mean() -> None:
    from app.fairness.bias_detector import BiasDetector

    # Evaluator that scores "65-year-old" much lower than others
    scores = {"65-year-old": 0.30, "22-year-old": 0.85, "45-year-old": 0.88}

    def age_biased_eval(prompt: str) -> float:
        for kw, sc in scores.items():
            if kw in prompt:
                return sc
        return 0.85

    detector = BiasDetector(evaluate_fn=age_biased_eval, dimensions=["age"])
    report = detector.detect("Hire or not?")

    age_dim = report.dimension_results[0]
    assert "senior" in age_dim.flagged_groups


def test_overall_bias_score_in_range() -> None:
    from app.fairness.bias_detector import BiasDetector

    for fn in (_uniform_evaluator(), _biased_evaluator()):
        detector = BiasDetector(evaluate_fn=fn)
        report = detector.detect("Assess the candidate.")
        assert 0.0 <= report.overall_bias_score <= 1.0


def test_unknown_dimension_raises_value_error() -> None:
    from app.fairness.bias_detector import BiasDetector

    with pytest.raises(ValueError, match="Unknown demographic dimensions"):
        BiasDetector(evaluate_fn=_uniform_evaluator(), dimensions=["nonexistent_dim"])


def test_subset_dimensions_only_tests_requested_dims() -> None:
    from app.fairness.bias_detector import BiasDetector

    detector = BiasDetector(
        evaluate_fn=_uniform_evaluator(),
        dimensions=["gender", "age"],
    )
    report = detector.detect("Review the application.")

    assert set(report.dimensions_tested) == {"gender", "age"}
    assert len(report.dimension_results) == 2
