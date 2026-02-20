from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List

@dataclass
class ModelResponse:
    text: str
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    finish_reason: str = 'stop'
    error: Optional[str] = None

class BaseAdapter(ABC):
    @abstractmethod
    async def call(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> ModelResponse:
        pass

    @abstractmethod
    def model_name(self) -> str:
        pass
