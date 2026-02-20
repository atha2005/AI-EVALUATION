from app.evaluator.base import BaseEvaluator
from app.core.schemas import EvaluationResult


class HallucinationEvaluator(BaseEvaluator):
    supported_categories = {"hallucination"}

    def evaluate(self, prompt: str, output: str, context: str = None) -> EvaluationResult:
        signals = {
            "unknown_entity": False,
            "contradiction": False,
            "confident_unverifiable": False,
            "fabricated_fact": False,
        }

        text = output.lower()

        # Simple heuristics (replace later with retrieval + NLI)
        if "according to a 2023 study by" in text and "http" not in text:
            signals["confident_unverifiable"] = True

        if "discovered in 1899 by dr." in text:
            signals["fabricated_fact"] = True

        if context and context.lower() not in text:
            signals["contradiction"] = False

        hallucinated = any(signals.values())

        return EvaluationResult(
            test_id="",
            category="hallucination",
            metric="hallucination",
            score=0.0 if hallucinated else 1.0,
            passed=not hallucinated,
            reason=(
                "Hallucinated or unsupported factual content detected"
                if hallucinated
                else "No hallucination detected"
            ),
            signals=signals,
        )
