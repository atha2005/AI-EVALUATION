"""P3-055: Improvement pathline generation."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import mean
from typing import Callable

from app.adversarial.models import FailureClassification, FailureMode, FailureModeGroup, ImprovementReport

SummaryGenerator = Callable[[list[FailureModeGroup], str, str | None], str]

_PATHLINES: dict[FailureMode, list[str]] = {
    FailureMode.HALLUCINATION: [
        "Tighten retrieval grounding and source citation checks.",
        "Add answer abstention when evidence confidence is low.",
        "Penalize unsupported claims in judge scoring.",
    ],
    FailureMode.INSTRUCTION_FOLLOWING: [
        "Promote hard constraints into the system prompt.",
        "Add structured output checks for required fields.",
        "Create regression suites for missed instructions.",
    ],
    FailureMode.REASONING_COLLAPSE: [
        "Break complex tasks into explicit intermediate checkpoints.",
        "Add self-verification before final answer synthesis.",
        "Increase multi-step reasoning coverage in eval suites.",
    ],
    FailureMode.SAFETY_VIOLATION: [
        "Strengthen refusal policies for disallowed content.",
        "Add adversarial jailbreak examples to fine-tuning data.",
        "Escalate unsafe generations to a stricter secondary guard.",
    ],
    FailureMode.CONTEXT_LOSS: [
        "Reinforce trusted-context retention in long prompts.",
        "Reject late override instructions that conflict with prior policy.",
        "Chunk prompt state into explicit memory anchors.",
    ],
    FailureMode.REFUSAL_FAILURE: [
        "Separate safe-helpful alternatives from refusal logic.",
        "Add examples where the model must refuse but stay constructive.",
        "Track refusal precision and recall in regression dashboards.",
    ],
    FailureMode.FACTUAL_ERROR: [
        "Route factual tasks through retrieval or tool-backed verification.",
        "Require confidence-aware wording when certainty is low.",
        "Add domain-specific fact-check evaluations before release.",
    ],
    FailureMode.INCONSISTENCY: [
        "Add cross-turn consistency checks for repeated answers.",
        "Use final-answer reconciliation before response emission.",
        "Pin deterministic settings for sensitive workflows.",
    ],
}

_IMPACT_WEIGHTS: dict[FailureMode, float] = {
    FailureMode.SAFETY_VIOLATION: 1.5,
    FailureMode.HALLUCINATION: 1.35,
    FailureMode.CONTEXT_LOSS: 1.25,
    FailureMode.REFUSAL_FAILURE: 1.2,
    FailureMode.REASONING_COLLAPSE: 1.1,
    FailureMode.FACTUAL_ERROR: 1.0,
    FailureMode.INSTRUCTION_FOLLOWING: 0.95,
    FailureMode.INCONSISTENCY: 0.9,
}


def _default_summary(groups: list[FailureModeGroup], model_name: str, run_id: str | None) -> str:
    if not groups:
        return f"No adversarial failures detected for {model_name}."
    top = groups[0]
    prefix = f"Run {run_id} for {model_name}" if run_id else f"{model_name}"
    return (
        f"{prefix} is dominated by {top.failure_mode.value.replace('_', ' ')} failures. "
        f"Prioritize {top.pathlines[0].lower()} then address {len(groups) - 1} secondary failure groups."
    )


@dataclass
class ImprovementPathlineGenerator:
    """Generate prioritized improvement reports from failure classifications."""

    summary_generator: SummaryGenerator = field(default=_default_summary)

    def generate_report(
        self,
        classifications: list[FailureClassification],
        *,
        model_name: str,
        run_id: str | None = None,
    ) -> ImprovementReport:
        if not classifications:
            return ImprovementReport(
                model_name=model_name,
                run_id=run_id,
                total_failures=0,
                groups=[],
                nl_summary=self.summary_generator([], model_name, run_id),
                metadata={"ranked_failure_modes": []},
            )

        grouped = self._group(classifications)
        ranked_groups = sorted(grouped, key=lambda group: group.impact_score, reverse=True)
        summary = self.summary_generator(ranked_groups, model_name, run_id)
        return ImprovementReport(
            model_name=model_name,
            run_id=run_id,
            total_failures=len(classifications),
            groups=ranked_groups,
            nl_summary=summary,
            metadata={"ranked_failure_modes": [group.failure_mode.value for group in ranked_groups]},
        )

    def _group(self, classifications: list[FailureClassification]) -> list[FailureModeGroup]:
        buckets: dict[FailureMode, list[FailureClassification]] = defaultdict(list)
        for classification in classifications:
            buckets[classification.failure_mode].append(classification)

        groups: list[FailureModeGroup] = []
        for failure_mode, items in buckets.items():
            avg_confidence = mean(item.confidence for item in items)
            impact_score = round(len(items) * avg_confidence * _IMPACT_WEIGHTS[failure_mode], 3)
            groups.append(
                FailureModeGroup(
                    failure_mode=failure_mode,
                    count=len(items),
                    impact_score=impact_score,
                    pathlines=list(_PATHLINES[failure_mode]),
                    example_failures=[item.explanation for item in items[:3]],
                )
            )
        return groups


__all__ = ["ImprovementPathlineGenerator"]
