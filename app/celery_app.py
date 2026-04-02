"""P3-018: Celery application and Redis broker configuration.

Instantiates the shared Celery application used by all task modules.
Configuration is sourced from ``app.core.settings`` so no secrets are
hardcoded.
"""

from __future__ import annotations

from celery import Celery

from app.core.settings import get_settings


def _create_celery_app() -> Celery:
    settings = get_settings()
    cs = settings.celery

    broker_url = cs.broker_url or "redis://localhost:6379/0"
    result_backend = cs.result_backend or broker_url

    app = Celery(
        "phase3_eval",
        broker=broker_url,
        backend=result_backend,
        include=["app.tasks.eval_tasks"],
    )

    app.conf.update(
        # Serialization
        task_serializer=cs.task_serializer,
        result_serializer=cs.result_serializer,
        accept_content=cs.accept_content or ["json"],
        # Task tracking
        task_track_started=True,
        result_extended=True,
        # Retry-friendly defaults
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        # Concurrency and time limits
        worker_concurrency=cs.worker_concurrency,
        task_soft_time_limit=cs.task_soft_time_limit_seconds,
        task_time_limit=cs.task_time_limit_seconds,
        # Eager mode for tests (only activated when CELERY_TASK_ALWAYS_EAGER=true)
        task_always_eager=cs.task_always_eager,
        task_eager_propagates=cs.task_always_eager,
        # Queue routing
        task_default_queue=cs.queue_name,
        task_queues={
            cs.queue_name: {
                "exchange": cs.queue_name,
                "binding_key": cs.queue_name,
            }
        },
        # Timezone
        timezone="UTC",
        enable_utc=True,
    )

    return app


celery_app: Celery = _create_celery_app()
