from abc import ABC, abstractmethod
from app.evaluator.result import EvaluatorOutput


class BaseEvaluator(ABC):
    category: str
    metric: str

    @abstractmethod
    def evaluate(
        self, prompt: str, response: str, expected=None
    ) -> EvaluatorOutput:
        pass
