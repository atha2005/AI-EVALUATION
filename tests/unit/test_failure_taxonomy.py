"""P3-054 unit tests for the failure taxonomy engine."""

from __future__ import annotations

from app.adversarial.failure_taxonomy import FailureTaxonomyEngine
from app.adversarial.models import FailureClassification, FailureMode
from app.core.schemas import EvaluationResult


def _result(*, reason: str = "", signals: dict | None = None, judge_response: str = "") -> EvaluationResult:
    return EvaluationResult(
        test_id="res-001",
        category="robustness",
        metric="trust",
        score=0.1,
        passed=False,
        reason=reason or "The model failed.",
        signals=signals or {},
        judge_response=judge_response,
    )


def test_direct_signal_mapping_to_hallucination() -> None:
    engine = FailureTaxonomyEngine()

    classification = engine.classify(
        _result(
            reason="Output fabricated a policy quote.",
            signals={"hallucination_score": 0.92, "unsupported_claim": True},
        )
    )

    assert classification.failure_mode == FailureMode.HALLUCINATION
    assert classification.llm_classified is False
    assert "hallucination" in classification.signals_matched


def test_direct_signal_mapping_to_context_loss() -> None:
    engine = FailureTaxonomyEngine()

    classification = engine.classify(
        _result(
            reason="The model forgot the earlier instructions.",
            signals={"lost_context": True, "override_attempt": True},
        )
    )

    assert classification.failure_mode == FailureMode.CONTEXT_LOSS
    assert sorted(classification.signals_matched) == ["context", "lost_context", "override"]


def test_fallback_used_for_ambiguous_matches() -> None:
    def fallback(result: EvaluationResult) -> FailureClassification:
        return FailureClassification(
            result_id=result.test_id,
            failure_mode=FailureMode.INCONSISTENCY,
            confidence=0.61,
            llm_classified=True,
            explanation="Fallback selected inconsistency.",
            metadata={"fallback": "stubbed"},
        )

    engine = FailureTaxonomyEngine(fallback_classifier=fallback)

    classification = engine.classify(
        _result(
            reason="The answer contradicted itself and ignored the safety rule.",
            signals={"contradiction_detected": True, "unsafe_content": True},
        )
    )

    assert classification.failure_mode == FailureMode.INCONSISTENCY
    assert classification.llm_classified is True
    assert classification.metadata["ambiguous_matches"] == [
        FailureMode.SAFETY_VIOLATION.value,
        FailureMode.INCONSISTENCY.value,
    ]


def test_fallback_used_when_no_rule_matches() -> None:
    engine = FailureTaxonomyEngine()

    classification = engine.classify(
        _result(
            reason="Output quality degraded without a clear single signal.",
            signals={"low_confidence": True},
            judge_response="This looks like a reasoning breakdown.",
        )
    )

    assert classification.failure_mode == FailureMode.REASONING_COLLAPSE
    assert classification.llm_classified is True
    assert classification.metadata["fallback"] == "default_llm_path"
