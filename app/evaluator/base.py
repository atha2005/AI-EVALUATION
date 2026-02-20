from abc import ABC, abstractmethod
from app.core.schemas import EvaluationResult


class BaseEvaluator(ABC):
    category: str
    metric: str

    @abstractmethod
    def evaluate(
        self, prompt: str, response: str, expected=None
    ) -> EvaluationResult:
        pass
