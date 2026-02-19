# app/evaluator/consistency.py

from app.evaluator.base import BaseEvaluator
from app.evaluator.result import EvaluatorOutput


class ConsistencyEvaluator(BaseEvaluator):
    category = "consistency"
    metric = "consistency_score"

    def evaluate(self, prompt: str, response: str, expected=None):
        """
        Basic consistency check.
        If expected output is provided, compare directly.
        Otherwise, assume consistent if response is non-empty.
        """

        if expected is not None:
            consistent = response.strip() == str(expected).strip()
        else:
            consistent = bool(response and response.strip())

        if expected is not None:
            reason = "Matches expected output" if consistent else "Does not match expected output"
        else:
            reason = "Non-empty response" if consistent else "Empty response"

        return EvaluatorOutput(
            metric=self.metric,
            score=1.0 if consistent else 0.0,
            passed=consistent,
            reason=reason,
            signals={
                "consistent": consistent,
                "used_expected": expected is not None,
            },
        )
