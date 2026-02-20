# DEPRECATED: import from app.core.schemas instead.
from dataclasses import dataclass
from typing import Any, Dict, Optional

@dataclass
class EvaluationResult:
    metric: str
    score: float        # 0.0 - 1.0
    passed: bool
    reason: str = " "
    signals: Optional[Dict[str, Any]] = None

    def __post_init__(self) -> None:
        if self.signals is None:
            self.signals = {}
