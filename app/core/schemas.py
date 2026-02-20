'''Canonical domain schemas. Import from here — not from app/models.py or app/metrics/result.py.'''

from datetime import datetime
from enum import Enum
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


class EvaluatedBy(str, Enum):
    HEURISTIC = "heuristic"
    LLM_JUDGE = "llm_judge"
    EMBEDDING = "embedding"


class EvaluationResult(BaseModel):
    test_id: str
    category: str
    metric: str
    score: float  # 0.0 to 1.0
    passed: bool
    reason: str = ""  # always populate
    signals: dict = Field(default_factory=dict)
    judge_prompt: str = ""  # full prompt sent to judge
    judge_response: str = ""  # raw response from judge
    evaluated_by: EvaluatedBy = EvaluatedBy.HEURISTIC
    latency_ms: float = 0.0  # evaluation latency
    judge_model: str = ""  # which model was the judge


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


__all__ = [
    "TestCase",
    "EvaluationResult",
    "ModelRecord",
    "EvaluationRun",
    "EvaluatedBy",
]
