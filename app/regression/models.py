from datetime import datetime
from typing import Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class BaselineTag(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    run_id: str
    model_id: str
    model_name: str
    set_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    set_by: str = "system"  # user or 'system'
    reason: str = ""  # why this was chosen as baseline
    metrics: dict = Field(default_factory=dict)  # snapshot of metrics at tag time


class MetricDelta(BaseModel):
    metric: str
    baseline_value: float
    current_value: float
    delta: float  # current - baseline
    percent_change: float  # (delta / baseline) * 100
    status: Literal["improved", "regressed", "stable", "new"]


class RegressionReport(BaseModel):
    run_id: str
    baseline_run_id: str
    model_name: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    deltas: list  # List[MetricDelta]
    regressions: list  # List[MetricDelta] where status == 'regressed'
    improvements: list  # List[MetricDelta] where status == 'improved'
    overall_status: Literal["PASS", "REGRESSION_WARNING", "REGRESSION_BLOCK"]
