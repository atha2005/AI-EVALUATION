# DEPRECATED: import from app.core.schemas instead.
from pydantic import BaseModel, Field


class EvaluatorOutput(BaseModel):
    metric: str
    score: float
    passed: bool
    reason: str = " "
    signals: dict = Field(default_factory=dict)
