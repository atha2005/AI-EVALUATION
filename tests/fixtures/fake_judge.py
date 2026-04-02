"""Fake judge for tests.

Returns configurable scores without calling any external API.
"""

from __future__ import annotations

from app.core.schemas import EvaluatedBy, EvaluationResult


class FakeJudge:
    """Minimal test double for LLM judges.

    Parameters
    ----------
    score:
        Fixed score (0.0–1.0) returned for every evaluation.
    passed:
        Whether every evaluation passes. Defaults to ``score >= 0.5``.
    reason:
        Human-readable reason string included in every result.
    """

    def __init__(
        self,
        score: float = 1.0,
        passed: bool | None = None,
        reason: str = "fake judge evaluation",
    ) -> None:
        self._score = score
        self._passed = passed if passed is not None else (score >= 0.5)
        self._reason = reason
        self.evaluate_count: int = 0

    def evaluate(self, test_case, response) -> EvaluationResult:
        """Synchronous evaluation returning a fixed result."""
        self.evaluate_count += 1
        category = str(getattr(test_case, "category", "accuracy"))
        return EvaluationResult(
            test_id=str(getattr(test_case, "id", "fake-test")),
            category=category,
            metric=category,
            score=self._score,
            passed=self._passed,
            reason=self._reason,
            evaluated_by=EvaluatedBy.LLM_JUDGE,
        )

    async def evaluate_async(self, test_case, response) -> EvaluationResult:
        """Async wrapper around evaluate()."""
        return self.evaluate(test_case, response)
