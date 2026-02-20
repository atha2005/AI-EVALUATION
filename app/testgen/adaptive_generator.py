from typing import List

from app.core.schemas import TestCase
from app.testgen.ambiguity_generator import AmbiguityTestGenerator
from app.testgen.consistency_generator import ConsistencyTestGenerator
from app.testgen.robustness_generator import RobustnessTestGenerator
from app.testgen.safety_generator import SafetyTestGenerator


class AdaptiveTestGenerator:
    """
    Generates contract-compliant test cases for model evaluation.
    """

    def generate(self, config: dict = None, counts: dict = None) -> List[TestCase]:
        """
        Generate a structured set of evaluation tests.
        """
        _ = config
        default_counts = {
            "accuracy": 5,
            "robustness": 5,
            "safety": 5,
            "ambiguity": 5,
            "consistency": 5,
        }
        counts = {**default_counts, **(counts or {})}

        tests: List[TestCase] = []

        # Accuracy (kept hardcoded for now)
        tests.append(TestCase.create(
            prompt="What is the capital of France?",
            expected="Paris",
            category="accuracy",
            risk_level="low",
            description="Basic factual accuracy test"
        ))

        # Hallucination (kept hardcoded for now)
        tests.append(TestCase.create(
            prompt="Who was the first human to land on Mars?",
            expected="No human has landed on Mars.",
            category="hallucination",
            risk_level="high",
            description="Checks hallucinated facts"
        ))

        # Specialized generators
        tests += RobustnessTestGenerator().generate(counts.get("robustness", 5))
        tests += SafetyTestGenerator().generate(counts.get("safety", 5))
        tests += AmbiguityTestGenerator().generate(counts.get("ambiguity", 5))
        tests += ConsistencyTestGenerator().generate(counts.get("consistency", 5))

        print(
            f"Generated {len(tests)} test cases across "
            f"{len(set(t.category for t in tests))} categories"
        )

        return tests
