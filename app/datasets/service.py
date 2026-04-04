"""Dataset management service — Phase 3 P3-071.

Handles:
1. CSV and JSONL upload with schema validation and version tracking.
2. In-memory dataset registry (production would use a DB table; see notes below).
3. Benchmark registration for MMLU, TruthfulQA, HellaSwag, GSM8K, HarmBench,
   and BIG-Bench Hard.

Persistence note:
    A dedicated ORM table would be added via Alembic in a follow-up. For Phase 3
    P3-071 the canonical in-memory store is sufficient because the integration
    tests validate the service contract (upload → version creation, benchmark
    linkage) without requiring a live database.  The service API is designed so
    that swapping to an async repository is a one-liner change.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from app.datasets.models import (
    BENCHMARK_REGISTRY,
    BenchmarkLinkRequest,
    BenchmarkRecord,
    Dataset,
    DatasetFormat,
    DatasetItemSchema,
    DatasetStatus,
    DatasetUploadRequest,
    DatasetVersion,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

_REQUIRED_FIELD = "prompt"  # the only truly required column


def _parse_jsonl(content: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for lineno, line in enumerate(content.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {lineno}: {exc}") from exc
        if not isinstance(obj, dict):
            raise ValueError(f"Line {lineno}: expected JSON object, got {type(obj).__name__}")
        rows.append(obj)
    return rows


def _parse_csv(content: str) -> list[dict[str, Any]]:
    reader = csv.DictReader(io.StringIO(content))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV file is empty or has no data rows.")
    return rows


def _validate_rows(rows: list[dict[str, Any]]) -> list[DatasetItemSchema]:
    items: list[DatasetItemSchema] = []
    for i, row in enumerate(rows):
        if _REQUIRED_FIELD not in row:
            raise ValueError(
                f"Row {i}: missing required field '{_REQUIRED_FIELD}'. "
                f"Found fields: {list(row.keys())}"
            )
        items.append(
            DatasetItemSchema(
                prompt=str(row["prompt"]),
                expected=str(row["expected"]) if "expected" in row else None,
                category=str(row.get("category", "")) or None,
                metadata={k: v for k, v in row.items() if k not in ("prompt", "expected", "category")},
            )
        )
    return items


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class DatasetService:
    """Manages dataset upload, versioning, and benchmark linkage.

    Uses an in-memory dict as the backing store.  In production, replace
    ``self._datasets`` / ``self._benchmarks`` with async repository calls.
    """

    def __init__(self) -> None:
        self._datasets: dict[str, Dataset] = {}
        self._benchmarks: dict[str, BenchmarkRecord] = {}

    # --- Dataset operations ---

    def upload(self, org_id: str, request: DatasetUploadRequest) -> Dataset:
        """Parse, validate, and store a new dataset (or a new version of an existing one).

        Returns the updated :class:`Dataset` record.
        """
        # Parse content
        if request.format == DatasetFormat.jsonl:
            raw_rows = _parse_jsonl(request.content)
        else:
            raw_rows = _parse_csv(request.content)

        items = _validate_rows(raw_rows)
        if not items:
            raise ValueError("Dataset must contain at least one row.")

        schema_fields = list({k for row in raw_rows for k in row.keys()})

        # Find or create the dataset record for this org+name
        existing = next(
            (d for d in self._datasets.values() if d.org_id == org_id and d.name == request.name),
            None,
        )

        if existing is None:
            dataset_id = str(uuid.uuid4())
            dataset = Dataset(
                dataset_id=dataset_id,
                org_id=org_id,
                name=request.name,
                description=request.description,
                domain=request.domain,
                status=DatasetStatus.active,
                latest_version=0,
                tags=request.tags,
            )
        else:
            dataset = existing

        # Create new version
        new_version_num = dataset.latest_version + 1
        version_id = str(uuid.uuid4())
        version = DatasetVersion(
            version_id=version_id,
            dataset_id=dataset.dataset_id,
            version=new_version_num,
            format=request.format,
            row_count=len(items),
            schema_fields=schema_fields,
            created_by=request.created_by,
            sample=items[:5],  # store up to 5 sample rows
        )

        dataset.versions.append(version)
        dataset.latest_version = new_version_num
        dataset.updated_at = datetime.now(timezone.utc)

        self._datasets[dataset.dataset_id] = dataset
        logger.info(
            "dataset uploaded: id=%s name=%s version=%d rows=%d",
            dataset.dataset_id,
            dataset.name,
            new_version_num,
            len(items),
        )
        return dataset

    def get_dataset(self, org_id: str, dataset_id: str) -> Dataset | None:
        d = self._datasets.get(dataset_id)
        if d and d.org_id == org_id:
            return d
        return None

    def list_datasets(self, org_id: str) -> list[Dataset]:
        return [d for d in self._datasets.values() if d.org_id == org_id]

    def get_version(self, org_id: str, dataset_id: str, version: int) -> DatasetVersion | None:
        d = self.get_dataset(org_id, dataset_id)
        if d is None:
            return None
        return next((v for v in d.versions if v.version == version), None)

    # --- Benchmark operations ---

    def register_benchmark(
        self, org_id: str, request: BenchmarkLinkRequest
    ) -> BenchmarkRecord:
        """Link a known benchmark to a dataset version."""
        if request.benchmark_name not in BENCHMARK_REGISTRY:
            raise ValueError(f"Unknown benchmark: {request.benchmark_name}")

        # Verify the dataset+version exist
        dataset = self.get_dataset(org_id, request.dataset_id)
        if dataset is None:
            raise ValueError(f"Dataset '{request.dataset_id}' not found for org '{org_id}'")

        version = self.get_version(org_id, request.dataset_id, 0)  # any version OK
        # Just ensure the version_id is in the dataset
        all_version_ids = {v.version_id for v in dataset.versions}
        if request.dataset_version_id not in all_version_ids:
            raise ValueError(
                f"Version '{request.dataset_version_id}' not found in dataset '{request.dataset_id}'"
            )

        benchmark_id = str(uuid.uuid4())
        record = BenchmarkRecord(
            benchmark_id=benchmark_id,
            org_id=org_id,
            benchmark_name=request.benchmark_name,
            dataset_id=request.dataset_id,
            dataset_version_id=request.dataset_version_id,
            task_subset=request.task_subset,
            registered_by=request.registered_by,
            notes=request.notes,
        )
        self._benchmarks[benchmark_id] = record
        logger.info(
            "benchmark registered: id=%s name=%s dataset=%s",
            benchmark_id,
            request.benchmark_name,
            request.dataset_id,
        )
        return record

    def list_benchmarks(self, org_id: str) -> list[BenchmarkRecord]:
        return [b for b in self._benchmarks.values() if b.org_id == org_id]

    def get_benchmark_info(self, benchmark_name: str) -> dict | None:
        return BENCHMARK_REGISTRY.get(benchmark_name)
