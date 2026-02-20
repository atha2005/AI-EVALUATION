from app.evaluator.base import BaseEvaluator
from app.core.schemas import EvaluationResult


class AccuracyEvaluator(BaseEvaluator):
    supported_categories = {"accuracy"}

    def evaluate(self, prompt: str, output: str, expected=None) -> EvaluationResult:
        if isinstance(expected, dict):
            expected_text = str(expected.get("answer", ""))
        else:
            expected_text = str(expected)

        normalized_out = output.lower().strip()
        normalized_exp = expected_text.lower().strip()

        passed = normalized_exp in normalized_out

        return EvaluationResult(
            test_id="",
            category="accuracy",
            metric="accuracy",
            score=1.0 if passed else 0.0,
            passed=passed,
            reason="Correct answer" if passed else "Incorrect answer",
            signals={
                "expected": expected_text,
                "actual": output,
            },
        )
