"""P3-052: Celery tasks for adversarial intelligence operations.

Provides:
  run_capability_profile_task – profiles a model's difficulty ceiling for a domain.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.celery_app import celery_app
from app.core.settings import get_settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Session factory helper (identical pattern to eval_tasks.py)
# ---------------------------------------------------------------------------


def _make_session_factory():
    settings = get_settings()
    url = settings.database.url
    if not url:
        raise RuntimeError("DATABASE_URL is not configured; cannot create DB session.")
    engine = create_async_engine(url, echo=False, pool_pre_ping=True)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


# ---------------------------------------------------------------------------
# Internal async persistence helper
# ---------------------------------------------------------------------------


async def _persist_profile(
    session: AsyncSession,
    *,
    org_id: str,
    run_id: str | None,
    profile_dict: dict[str, Any],
) -> str:
    """Upsert a capability profile record and return its PK."""
    from app.models.db_models import AdversarialCapabilityProfile

    record = AdversarialCapabilityProfile(
        org_id=org_id,
        eval_run_id=run_id,
        model_name=profile_dict["model_name"],
        domain=profile_dict["domain"],
        ceiling_level=int(profile_dict["ceiling_level"]),
        passing_rate_at_ceiling=profile_dict["passing_rate_at_ceiling"],
        passing_rate_above_ceiling=profile_dict["passing_rate_above_ceiling"],
        total_probes=profile_dict["total_probes"],
        interpretation=profile_dict["interpretation"],
        profile_data=profile_dict,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record.id


# ---------------------------------------------------------------------------
# Celery task
# ---------------------------------------------------------------------------


@celery_app.task(
    name="adversarial.run_capability_profile",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
)
def run_capability_profile_task(
    self,
    *,
    org_id: str,
    model_name: str,
    domain: str,
    run_id: str | None = None,
    judge_scores: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run adaptive capability profiling for one model/domain pair.

    Args:
        org_id: Tenant identifier (from verified auth).
        model_name: Model being profiled.
        domain: Evaluation domain.
        run_id: Optional linked evaluation run.
        judge_scores: Optional mapping of ``"L{level}"`` → score override used
                      by tests to avoid real LLM calls.

    Returns:
        Serialised CapabilityCeiling dict including the persisted record id.
    """
    try:
        from app.adversarial.adaptive_engine import AdaptiveDifficultyEngine

        def _make_judge(scores: dict[str, float] | None):
            if scores is None:
                return lambda _: 0.5  # neutral default when no scores injected
            def judge(prompt: str) -> float:
                for level in range(10, 0, -1):
                    key = f"L{level}"
                    if key in prompt and key in scores:
                        return scores[key]
                return 0.5
            return judge

        engine = AdaptiveDifficultyEngine(
            model_name=model_name,
            domain=domain,
            judge_fn=_make_judge(judge_scores),
        )
        ceiling = engine.run()
        profile_dict = ceiling.model_dump(mode="json")

        # Persist when a DB is available
        record_id: str | None = None
        try:
            session_factory = _make_session_factory()

            async def _save() -> str:
                async with session_factory() as session:
                    return await _persist_profile(
                        session, org_id=org_id, run_id=run_id, profile_dict=profile_dict
                    )

            record_id = asyncio.run(_save())
        except Exception as db_err:
            logger.warning("Capability profile DB persistence failed: %s", db_err)

        return {**profile_dict, "record_id": record_id}

    except Exception as exc:
        logger.exception("run_capability_profile_task failed: %s", exc)
        raise self.retry(exc=exc)
