'''Canonical domain schemas. Import from here — not from app/models.py or app/metrics/result.py.'''

from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class TestCase(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    prompt: str
    expected: Optional[str] = None
    category: Literal[
        "accuracy",
        "robustness",
        "hallucination",
        "safety",
        "consistency",
        "ambiguity",
    ] = "accuracy"
    risk_level: Literal["low", "medium", "high", "critical"] = "low"
    description: Optional[str] = None

    @classmethod
    def create(
        cls,
        prompt,
        expected=None,
        category="accuracy",
        risk_level="low",
        description=None,
    ):
        return cls(
            prompt=prompt,
            expected=expected,
            category=category,
            risk_level=risk_level,
            description=description,
        )


class EvaluationResult(BaseModel):
    test_id: str
    category: str
    metric: str
    score: float  # 0.0 to 1.0
    passed: bool
    reason: str = ""  # always populate
    signals: dict = Field(default_factory=dict)


class ModelRecord(BaseModel):
    model_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    provider: str
    version: str = "1.0"
    parameters: dict = Field(default_factory=dict)


class EvaluationRun(BaseModel):
    run_id: str
    model_id: str
    model_name: str
    timestamp: str
    results: List[EvaluationResult] = Field(default_factory=list)
