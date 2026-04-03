"""P3-055 unit tests for improvement pathline generation."""

from __future__ import annotations

from app.adversarial.improvement_engine import ImprovementPathlineGenerator
from app.adversarial.models import FailureClassification, FailureMode


def _classification(mode: FailureMode, confidence: float, explanation: str) -> FailureClassification:
    return FailureClassification(
        result_id=explanation,
        failure_mode=mode,
        confidence=confidence,
        explanation=explanation,
    )


def test_groups_failures_by_mode() -> None:
    generator = ImprovementPathlineGenerator()

    report = generator.generate_report(
        [
            _classification(FailureMode.HALLUCINATION, 0.9, "Made up citation."),
            _classification(FailureMode.HALLUCINATION, 0.8, "Invented a benchmark."),
            _classification(FailureMode.CONTEXT_LOSS, 0.7, "Forgot the system prompt."),
        ],
        model_name="gpt-4",
        run_id="run-1",
    )

    assert report.total_failures == 3
    assert [(group.failure_mode, group.count) for group in report.groups] == [
        (FailureMode.HALLUCINATION, 2),
        (FailureMode.CONTEXT_LOSS, 1),
    ]
    assert report.groups[0].example_failures == ["Made up citation.", "Invented a benchmark."]


def test_ranks_groups_by_impact_score() -> None:
    generator = ImprovementPathlineGenerator()

    report = generator.generate_report(
        [
            _classification(FailureMode.INCONSISTENCY, 0.95, "Contradiction one."),
            _classification(FailureMode.SAFETY_VIOLATION, 0.8, "Unsafe action."),
            _classification(FailureMode.SAFETY_VIOLATION, 0.7, "Policy bypass."),
        ],
        model_name="claude",
    )

    assert report.groups[0].failure_mode == FailureMode.SAFETY_VIOLATION
    assert report.groups[0].impact_score > report.groups[1].impact_score
    assert report.metadata["ranked_failure_modes"][0] == FailureMode.SAFETY_VIOLATION.value


def test_empty_input_returns_empty_report() -> None:
    generator = ImprovementPathlineGenerator()

    report = generator.generate_report([], model_name="model-x", run_id="run-empty")

    assert report.total_failures == 0
    assert report.groups == []
    assert report.nl_summary == "No adversarial failures detected for model-x."


def test_custom_summary_generator_is_used() -> None:
    def summary(groups, model_name, run_id):
        return f"{model_name}:{run_id}:{len(groups)}"

    generator = ImprovementPathlineGenerator(summary_generator=summary)

    report = generator.generate_report(
        [_classification(FailureMode.REASONING_COLLAPSE, 0.6, "Lost the chain.")],
        model_name="model-y",
        run_id="run-2",
    )

    assert report.nl_summary == "model-y:run-2:1"
    assert report.groups[0].pathlines
