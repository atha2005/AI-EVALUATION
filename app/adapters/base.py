from abc import ABC, abstractmethod
from typing import Dict

class ModelResponse:
    def __init__(self, text: str, latency: float, tokens: int):
        self.text = text
        self.latency = latency
        self.tokens = tokens

class BaseModelAdapter(ABC):
    @abstractmethod
    async def generate(self, prompt: str, params: Dict) -> ModelResponse:
        pass
        