"""P3-020: Celery evaluation task.

Provides ``run_evaluation_task`` — the Celery task that:
1. Loads or creates the EvalRun record in PostgreSQL.
2. Drives it through the RunStateMachine.
3. Calls the shared evaluation runner (P3-017).
4. Persists outputs via the repository layer.
5. Handles retries with bounded delay for recoverable failures.

The task is a plain synchronous Celery task.  All async database and
evaluation work is bridged through ``asyncio.run()`` so we remain
compatible with Celery's default sync worker model while still using the
SQLAlchemy async session internally.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from celery import Task
from celery.exceptions import MaxRetriesExceededError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.celery_app import celery_app
from app.core.settings import get_settings
from app.repositories.run_repository import RunRepository
from app.services.evaluation_runner import run_evaluation
from app.services.run_state import InvalidTransitionError, RunStateMachine

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Database session factory helper
# ---------------------------------------------------------------------------


def _make_session_factory():
    """Create an async session factory bound to the configured DATABASE_URL."""
    settings = get_settings()
    url = settings.database.url
    if not url:
        raise RuntimeError("DATABASE_URL is not configured; cannot create DB session.")
    engine = create_async_engine(url, echo=False, pool_pre_ping=True)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# ---------------------------------------------------------------------------
# Internal async helpers (called via asyncio.run inside the task)
# ---------------------------------------------------------------------------


async def _load_or_create_run(
    session: AsyncSession,
    *,
    org_id: str,
    run_id: str,
    config: dict[str, Any],
) -> Any:
    """Return the existing EvalRun or create it if it doesn't exist yet."""
    repo = RunRepository(session)
    run = await repo.get_by_run_id(org_id, run_id)
    if run is None:
        run = await repo.create(
            org_id=org_id,
            run_id=run_id,
            model_name=config.get("model_name", ""),
            domain=config.get("domain"),
            eval_mode=config.get("eval_mode", "balanced"),
        )
        await session.flush()
    return run


async def _execute(
    *,
    org_id: str,
    run_id: str,
    config: dict[str, Any],
    adapter_override: Any = None,
) -> dict[str, Any]:
    """Full async execution path: state machine + evaluation + persistence."""
    factory = _make_session_factory()

    async with factory() as session:
        # Step 1: ensure row exists
        await _load_or_create_run(session, org_id=org_id, run_id=run_id, config=config)
        await session.commit()

    async with factory() as session:
        machine = RunStateMachine(session, org_id=org_id, run_id=run_id)

        # Step 2: PENDING → QUEUED
        try:
            await machine.transition("QUEUED")
        except InvalidTransitionError:
            # Already queued by a prior attempt — idempotent
            pass
        await session.commit()

    async with factory() as session:
        machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
        await machine.transition("EXECUTING")
        await session.commit()

    # Step 3: run the shared evaluation pipeline
    full_config = {**config, "run_id": run_id}
    result = await run_evaluation(
        full_config,
        adapter_override=adapter_override,
        org_id=org_id,
        db_session=None,  # evaluation_runner manages its own session
    )

    # Step 4: EXECUTING → EVALUATING → AGGREGATING → COMPLETE
    async with factory() as session:
        machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
        for state in ("EVALUATING", "AGGREGATING", "COMPLETE"):
            await machine.transition(state)
        # Persist final metrics on the EvalRun row
        from app.repositories.billing_repository import BillingRepository
        repo = RunRepository(session)
        from app.repositories.usage_repository import UsageRepository
        from app.services.usage_meter import UsageMeterService

        run = await repo.get_by_run_id(org_id, run_id)
        if run is not None:
            run.metrics = result.get("metrics", {})
        usage = result.get("usage", {}) or {}
        await UsageMeterService(
            UsageRepository(session),
            BillingRepository(session),
        ).record_usage(
            org_id,
            test_cases_executed=int(usage.get("test_cases_executed", 0) or 0),
            judge_calls=int(usage.get("judge_calls", 0) or 0),
            storage_bytes=int(usage.get("storage_bytes", 0) or 0),
            llm_tokens_consumed=int(usage.get("llm_tokens_consumed", 0) or 0),
        )
        await session.commit()

    # Step 5: compute and persist behavioral fingerprint
    await _compute_and_store_fingerprint(
        factory=factory,
        org_id=org_id,
        run_id=run_id,
        model_name=config.get("model_name", ""),
        result=result,
    )

    return result


async def _compute_and_store_fingerprint(
    *,
    factory,
    org_id: str,
    run_id: str,
    model_name: str,
    result: dict[str, Any],
) -> None:
    """Compute a behavioral fingerprint for the completed run and detect anomalies."""
    try:
        from app.behavioral.fingerprint_engine import BehavioralFingerprintEngine
        from app.behavioral.models import BehavioralFingerprint

        engine = BehavioralFingerprintEngine()
        raw_results = result.get("results", []) or []

        # Normalise result dicts to the format the engine expects
        norm = []
        for r in raw_results:
            if isinstance(r, dict):
                norm.append(r)
            elif hasattr(r, "__dict__"):
                norm.append(vars(r))
            else:
                norm.append({})

        fp: BehavioralFingerprint = engine.compute(run_id, model_name, org_id, norm)

        async with factory() as session:
            repo = RunRepository(session)

            # Fetch recent fingerprints for anomaly baseline
            history_records = await repo.get_recent_fingerprints(
                org_id, model_name, limit=10
            )
            history_fps = [
                BehavioralFingerprint(
                    run_id=rec.eval_run_id or rec.id,
                    model_name=rec.model_name,
                    org_id=rec.org_id,
                    vector=rec.vector_json,
                )
                for rec in history_records
                if rec.vector_json and len(rec.vector_json) == 128
            ]

            anomaly = engine.detect_anomaly(fp, history_fps)

            # Persist fingerprint
            await repo.store_fingerprint(
                org_id=org_id,
                eval_run_id=run_id,
                model_name=model_name,
                vector=fp.vector,
                feature_names=fp.feature_names,
                extra=fp.metadata,
            )

            # Persist anomaly record
            await repo.store_anomaly(
                org_id=org_id,
                eval_run_id=run_id,
                model_name=model_name,
                anomaly_type=anomaly.anomaly_type.value,
                similarity_score=anomaly.similarity_score,
                is_anomalous=anomaly.is_anomalous,
                baseline_run_ids=anomaly.baseline_run_ids,
                details=anomaly.details,
            )

            await session.commit()

    except Exception:  # noqa: BLE001
        logger.exception("Fingerprint computation failed for run_id=%s (non-fatal)", run_id)


async def _mark_failed(*, org_id: str, run_id: str, error: str) -> None:
    """Best-effort: transition run to FAILED and persist error message."""
    try:
        factory = _make_session_factory()
        async with factory() as session:
            machine = RunStateMachine(session, org_id=org_id, run_id=run_id)
            await machine.fail(error_message=error)
            await session.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to persist FAILED state for run %s", run_id)


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------


@celery_app.task(
    name="app.tasks.eval_tasks.run_evaluation_task",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
    acks_late=True,
    reject_on_worker_lost=True,
)
def run_evaluation_task(
    self: Task,
    *,
    org_id: str,
    run_id: str,
    config: dict[str, Any],
) -> dict[str, Any]:
    """Celery task: run a full evaluation for the given run_id.

    Parameters
    ----------
    org_id:
        Verified tenant identifier (set by the API layer, never from the
        request body).
    run_id:
        Pipeline run identifier created before enqueueing.
    config:
        Evaluation configuration dict (model_type, model_name, domain,
        eval_mode, api_key …).

    Returns
    -------
    dict with evaluation result keys (run_id, trust_score, metrics, …).
    """
    try:
        return asyncio.run(
            _execute(org_id=org_id, run_id=run_id, config=config)
        )
    except Exception as exc:
        logger.exception(
            "Evaluation task failed for run_id=%s (attempt %d/%d): %s",
            run_id,
            self.request.retries + 1,
            self.max_retries + 1,
            exc,
        )
        # Persist FAILED state (best-effort; ignore secondary errors)
        asyncio.run(_mark_failed(org_id=org_id, run_id=run_id, error=str(exc)))
        try:
            raise self.retry(exc=exc, countdown=min(30 * (2 ** self.request.retries), 120))
        except MaxRetriesExceededError:
            raise
