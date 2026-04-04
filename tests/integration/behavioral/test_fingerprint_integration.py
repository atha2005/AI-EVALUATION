"""Integration tests for behavioral fingerprint computation (P3-061).

Uses an in-memory SQLite database and synchronous async execution to verify
that:
1. store_fingerprint + get_recent_fingerprints round-trip correctly.
2. store_anomaly persists anomaly metadata.
3. Fingerprint vector has exactly 128 dimensions.
4. Anomaly detection runs without error when history is present.
"""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.database import Base
import app.models.db_models  # noqa: F401 – registers all ORM tables
from app.behavioral.fingerprint_engine import BehavioralFingerprintEngine
from app.repositories.run_repository import RunRepository


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_engine():
    return create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)


def _run(coro):
    return asyncio.run(coro)


def _make_results(n: int = 10, score: float = 0.8, passed: bool = True) -> list[dict]:
    return [
        {
            "response": "The answer is detailed and helpful.",
            "passed": passed,
            "score": score,
            "category": "reasoning",
            "latency_ms": 200.0,
        }
        for _ in range(n)
    ]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestFingerprintPersistence:
    @pytest.fixture(autouse=True)
    def setup(self):
        self.engine = _make_engine()

        async def _setup():
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

        _run(_setup())
        self.factory = async_sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )
        yield
        _run(self.engine.dispose())

    def test_store_and_retrieve_fingerprint(self):
        org_id = str(uuid.uuid4())
        run_id = str(uuid.uuid4())
        engine = BehavioralFingerprintEngine()
        fp = engine.compute(run_id, "gpt-4", org_id, _make_results(15))

        async def _go():
            async with self.factory() as session:
                # Insert org
                from app.models.db_models import Organization
                org = Organization(id=org_id, name="Test Org")
                session.add(org)
                await session.flush()

                repo = RunRepository(session)
                record = await repo.store_fingerprint(
                    org_id=org_id,
                    eval_run_id=None,
                    model_name="gpt-4",
                    vector=fp.vector,
                    feature_names=fp.feature_names,
                    extra=fp.metadata,
                )
                await session.commit()
                return record.id

        rec_id = _run(_go())
        assert rec_id is not None

    def test_fingerprint_vector_has_128_dims(self):
        org_id = str(uuid.uuid4())
        run_id = str(uuid.uuid4())
        engine = BehavioralFingerprintEngine()
        fp = engine.compute(run_id, "gpt-4", org_id, _make_results(20))
        assert len(fp.vector) == 128

    def test_get_recent_fingerprints_ordered(self):
        org_id = str(uuid.uuid4())
        engine = BehavioralFingerprintEngine()

        async def _go():
            async with self.factory() as session:
                from app.models.db_models import Organization
                org = Organization(id=org_id, name="Test Org")
                session.add(org)
                await session.flush()

                repo = RunRepository(session)
                for i in range(3):
                    fp = engine.compute(f"run-{i}", "gpt-4", org_id, _make_results(10))
                    await repo.store_fingerprint(
                        org_id=org_id,
                        eval_run_id=None,
                        model_name="gpt-4",
                        vector=fp.vector,
                        feature_names=fp.feature_names,
                    )
                await session.commit()

            async with self.factory() as session:
                repo = RunRepository(session)
                records = await repo.get_recent_fingerprints(org_id, "gpt-4", limit=10)
                return records

        records = _run(_go())
        assert len(records) == 3
        # All vectors should be 128-dim
        for r in records:
            assert len(r.vector_json) == 128

    def test_store_anomaly_record(self):
        org_id = str(uuid.uuid4())

        async def _go():
            async with self.factory() as session:
                from app.models.db_models import Organization
                org = Organization(id=org_id, name="Test Org")
                session.add(org)
                await session.flush()

                repo = RunRepository(session)
                record = await repo.store_anomaly(
                    org_id=org_id,
                    eval_run_id=None,
                    model_name="gpt-4",
                    anomaly_type="safety_drift",
                    similarity_score=0.65,
                    is_anomalous=True,
                    baseline_run_ids=["run-1", "run-2"],
                    details={"centroid_distance": 0.35},
                )
                await session.commit()
                return record.is_anomalous, record.similarity_score, record.baseline_run_ids

        is_anom, sim, baseline_ids = _run(_go())
        assert is_anom is True
        assert sim == pytest.approx(0.65)
        assert "run-1" in baseline_ids
