'''Canonical domain schemas. Import from here — not from app/models.py or app/metrics/result.py.'''

from datetime import datetime
from enum import Enum
from typing import List, Literal, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class GeneratedBy(str, Enum):
    TEMPLATE = "template"
    AI = "ai"
    HUMAN = "human"
    IMPORTED = "imported"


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
    evaluation_criteria: List[str] = Field(default_factory=list)
    generated_by: GeneratedBy = GeneratedBy.TEMPLATE
    suite_id: Optional[str] = None
    system_prompt: Optional[str] = None
    domain: Optional[str] = None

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


class TestSuite(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    name: str
    model_id: Optional[str] = None
    domain: Optional[str] = None
    test_cases: List[TestCase] = Field(default_factory=list)
    is_locked: bool = False
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    version: int = 1


__all__ = [
    "TestCase",
    "EvaluationResult",
    "ModelRecord",
    "EvaluationRun",
    "EvaluatedBy",
    "GeneratedBy",
    "TestSuite",
]
