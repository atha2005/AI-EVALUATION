# Copyright 2024 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Dict, Any, List
import uuid

class Model(BaseModel):
    model_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    provider: str
    version: str
    parameters: Dict[str, Any]

class EvaluationResult(BaseModel):
    test_id: str
    category: str
    metric: str
    score: float
    passed: bool
    signals: Dict[str, Any]

class EvaluationRun(BaseModel):
    run_id: str
    model_id: str
    results: List[EvaluationResult] = Field(..., alias='metrics')

    class Config:
        populate_by_name = True

class Alert(BaseModel):
    alert_id: str = Field(default_factory=lambda: f"alrt-{uuid.uuid4()}")
    run_id: str
    model_name: str
    message: str
    severity: str  # e.g., "INFO", "WARN", "CRITICAL"
    timestamp: float
