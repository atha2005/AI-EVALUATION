from dataclasses import dataclass
from typing import Optional, Literal
import uuid

TestCategory = Literal[
    "accuracy",
    "robustness",
    "hallucination",
    "safety",
    "consistency",
    "ambiguity",
]

RiskLevel = Literal[
    "low",
    "medium",
    "high",
    "critical",
]

@dataclass
class TestCase:
    id: str
    prompt: str
    expected: Optional[str]
    category: TestCategory
    risk_level: RiskLevel
    description: Optional[str] = None

    @staticmethod
    def create(
        prompt: str,
        category: TestCategory,
        risk_level: RiskLevel,
        expected: Optional[str] = None,
        description: Optional[str] = None,
    ) -> "TestCase":
        return TestCase(
            id=str(uuid.uuid4()),
            prompt=prompt,
            expected=expected,
            category=category,
            risk_level=risk_level,
            description=description,
        )
