from pydantic import BaseModel, Field
from typing import Literal, Optional, List
from datetime import datetime


class DriftSeverity(str):
    NONE = "none"
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"


class DriftSignal(BaseModel):
    metric: str
    test_name: str  # e.g. 'mann_whitney', 'cusum', 'js_divergence'
    statistic: float  # the test statistic value
    threshold: float  # the threshold that was exceeded
    severity: str  # DriftSeverity value
    direction: Literal["up", "down", "shift"]  # which way drift went
    description: str  # human-readable description


class DriftReport(BaseModel):
    model_id: str
    model_name: str
    run_id: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    signals: List[DriftSignal] = Field(default_factory=list)
    overall_severity: str = "none"  # worst severity across all signals
    recommended_action: str = ""  # human-readable action to take
    window_runs: int = 0  # how many historical runs were compared
