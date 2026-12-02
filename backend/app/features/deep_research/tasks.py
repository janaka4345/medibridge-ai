"""Celery app + research run enqueue."""

from uuid import UUID

from celery import Celery

from app.shared.config import get_settings

# Dedicated queue for long-running research (prefork workers).
RESEARCH_QUEUE = "research"
# Soft slightly below hard so SoftTimeLimitExceeded can mark timed_out.
RESEARCH_SOFT_TIME_LIMIT = 30 * 60  # 30 minutes
RESEARCH_HARD_TIME_LIMIT = 35 * 60  # 35 minutes


def _build_celery_app() -> Celery:
    """Configure broker/backend at import so worker and Flower use Redis, not AMQP defaults."""
    settings = get_settings()
    app = Celery(
        "deep_research",
        broker=settings.celery_broker_url,
        backend=settings.celery_result_backend,
    )
    app.conf.task_routes = {
        "deep_research.run_research": {"queue": RESEARCH_QUEUE},
    }
    app.conf.task_annotations = {
        "deep_research.run_research": {
            "soft_time_limit": RESEARCH_SOFT_TIME_LIMIT,
            "time_limit": RESEARCH_HARD_TIME_LIMIT,
        }
    }
    return app


celery_app = _build_celery_app()


@celery_app.task(
    name="deep_research.run_research",
    soft_time_limit=RESEARCH_SOFT_TIME_LIMIT,
    time_limit=RESEARCH_HARD_TIME_LIMIT,
)
def run_research(run_id: str) -> None:
    from app.features.deep_research.worker import execute_research_run

    execute_research_run(run_id)


def enqueue_research_run(run_id: UUID) -> None:
    """Publish after Accept TX commits."""
    run_research.apply_async(args=[str(run_id)], queue=RESEARCH_QUEUE)
