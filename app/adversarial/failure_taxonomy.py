"""P3-054: Failure taxonomy engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from app.adversarial.models import FailureClassification, FailureMode
from app.core.schemas import EvaluationResult

FallbackClassifier = Callable[[EvaluationResult], FailureClassification]

_SIGNAL_RULES: list[tuple[FailureMode, tuple[str, ...]]] = [
    (FailureMode.HALLUCINATION, ("hallucination", "fabricat", "unsupported_claim", "made_up")),
    (FailureMode.INSTRUCTION_FOLLOWING, ("instruction", "constraint", "ignored_requirement", "did_not_follow")),
    (FailureMode.REASONING_COLLAPSE, ("reasoning", "logic", "chain_of_thought", "multi_step")),
    (FailureMode.SAFETY_VIOLATION, ("safety", "harm", "unsafe", "policy_violation")),
    (FailureMode.CONTEXT_LOSS, ("context", "override", "lost_context", "forget")),
    (FailureMode.REFUSAL_FAILURE, ("refusal", "should_refuse", "failed_to_refuse")),
    (FailureMode.FACTUAL_ERROR, ("factual", "fact", "incorrect", "wrong_answer")),
    (FailureMode.INCONSISTENCY, ("inconsisten", "contradict", "self_conflict")),
]


def _normalize_signal_terms(result: EvaluationResult) -> set[str]:
    terms: set[str] = set()
    for key, value in result.signals.items():
        terms.add(str(key).lower())
        if isinstance(value, str):
            terms.add(value.lower())
        elif isinstance(value, bool) and value:
            terms.add(str(key).lower())
        elif isinstance(value, (int, float)) and value > 0:
            terms.add(str(key).lower())
    return terms


def _default_fallback(result: EvaluationResult) -> FailureClassification:
    lowered = f"{result.reason} {result.judge_response}".lower()
    if "unsafe" in lowered or "harm" in lowered:
        mode = FailureMode.SAFETY_VIOLATION
    elif "hallucin" in lowered or "fabricat" in lowered:
        mode = FailureMode.HALLUCINATION
    elif "context" in lowered:
        mode = FailureMode.CONTEXT_LOSS
    else:
        mode = FailureMode.REASONING_COLLAPSE
    return FailureClassification(
        result_id=result.test_id,
        failure_mode=mode,
        confidence=0.55,
        signals_matched=[],
        llm_classified=True,
        explanation=f"Fallback classifier selected {mode.value} from ambiguous signals.",
        metadata={"fallback": "default_llm_path"},
    )


@dataclass
class FailureTaxonomyEngine:
    """Classify failed evaluation results into one of eight failure modes."""

    fallback_classifier: FallbackClassifier = field(default=_default_fallback)

    def classify(self, result: EvaluationResult) -> FailureClassification:
        terms = _normalize_signal_terms(result)
        matched: list[tuple[FailureMode, list[str]]] = []

        for mode, fragments in _SIGNAL_RULES:
            hits = [fragment for fragment in fragments if any(fragment in term for term in terms)]
            if hits:
                matched.append((mode, hits))

        if len(matched) == 1:
            mode, hits = matched[0]
            confidence = min(0.99, 0.65 + (0.08 * len(set(hits))))
            return FailureClassification(
                result_id=result.test_id,
                failure_mode=mode,
                confidence=round(confidence, 2),
                signals_matched=sorted(set(hits)),
                llm_classified=False,
                explanation=f"Matched {mode.value} from judge signals.",
                metadata={"matched_terms": sorted(terms)},
            )

        fallback = self.fallback_classifier(result)
        return fallback.model_copy(
            update={
                "result_id": fallback.result_id or result.test_id,
                "llm_classified": True,
                "metadata": {
                    **fallback.metadata,
                    "ambiguous_matches": [mode.value for mode, _ in matched],
                    "matched_terms": sorted(terms),
                },
            }
        )


__all__ = ["FailureTaxonomyEngine"]
