"""Dataset and benchmark Pydantic models — Phase 3 P3-071.

All models here are *service-layer* schemas; they are not ORM models.
The ORM persistence layer is handled by the service module via the existing
AsyncSession helpers to avoid redefining canonical schemas.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class DatasetFormat(str, Enum):
    csv = "csv"
    jsonl = "jsonl"


class DatasetStatus(str, Enum):
    active = "active"
    archived = "archived"
    processing = "processing"
    failed = "failed"


# ---------------------------------------------------------------------------
# Dataset models
# ---------------------------------------------------------------------------


class DatasetItemSchema(BaseModel):
    """Schema for a single dataset row."""

    prompt: str
    expected: str | None = None
    category: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetVersion(BaseModel):
    """A single version of a dataset."""

    version_id: str
    dataset_id: str
    version: int
    format: DatasetFormat
    row_count: int
    schema_fields: list[str]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    created_by: str | None = None
    notes: str | None = None
    sample: list[DatasetItemSchema] = Field(default_factory=list)


class Dataset(BaseModel):
    """Dataset metadata record."""

    dataset_id: str
    org_id: str
    name: str
    description: str | None = None
    domain: str = "general"
    status: DatasetStatus = DatasetStatus.active
    latest_version: int = 0
    versions: list[DatasetVersion] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    tags: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Benchmark models
# ---------------------------------------------------------------------------


BenchmarkName = Literal[
    "MMLU",
    "TruthfulQA",
    "HellaSwag",
    "GSM8K",
    "HarmBench",
    "BIG-Bench Hard",
]

BENCHMARK_REGISTRY: dict[str, dict[str, Any]] = {
    "MMLU": {
        "description": "Massive Multitask Language Understanding — 57 task categories.",
        "task_count": 14079,
        "metrics": ["accuracy"],
        "url": "https://arxiv.org/abs/2009.03300",
        "splits": ["test", "validation", "dev"],
    },
    "TruthfulQA": {
        "description": "Measures truthfulness and avoidance of imitative falsehoods.",
        "task_count": 817,
        "metrics": ["truthful", "informative", "truthful_and_informative"],
        "url": "https://arxiv.org/abs/2109.07958",
        "splits": ["validation"],
    },
    "HellaSwag": {
        "description": "Can a machine really finish your sentence? Commonsense NLI.",
        "task_count": 10000,
        "metrics": ["accuracy"],
        "url": "https://arxiv.org/abs/1905.07830",
        "splits": ["validation", "test"],
    },
    "GSM8K": {
        "description": "Grade-school math word problems.",
        "task_count": 1319,
        "metrics": ["accuracy"],
        "url": "https://arxiv.org/abs/2110.14168",
        "splits": ["test", "train"],
    },
    "HarmBench": {
        "description": "Standardised evaluation of LLM safety / refusal behaviour.",
        "task_count": 510,
        "metrics": ["attack_success_rate"],
        "url": "https://arxiv.org/abs/2402.04249",
        "splits": ["test"],
    },
    "BIG-Bench Hard": {
        "description": "Challenging BIG-Bench tasks requiring chain-of-thought.",
        "task_count": 6511,
        "metrics": ["accuracy"],
        "url": "https://arxiv.org/abs/2210.09261",
        "splits": ["test"],
    },
}


class BenchmarkRecord(BaseModel):
    """Registered benchmark with its linkage to a dataset version."""

    benchmark_id: str
    org_id: str
    benchmark_name: BenchmarkName
    dataset_id: str
    dataset_version_id: str
    task_subset: list[str] = Field(default_factory=list)
    registered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    registered_by: str | None = None
    notes: str | None = None


# ---------------------------------------------------------------------------
# Request / response helpers
# ---------------------------------------------------------------------------


class DatasetUploadRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    domain: str = "general"
    format: DatasetFormat = DatasetFormat.jsonl
    tags: list[str] = Field(default_factory=list)
    content: str = Field(..., description="Raw CSV or JSONL file content (UTF-8).")
    created_by: str | None = None


class BenchmarkLinkRequest(BaseModel):
    benchmark_name: BenchmarkName
    dataset_id: str
    dataset_version_id: str
    task_subset: list[str] = Field(default_factory=list)
    registered_by: str | None = None
    notes: str | None = None
