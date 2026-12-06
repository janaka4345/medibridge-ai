from typing import Any
from uuid import UUID

from celery import Celery

from crawler.config import get_crawler_settings
from crawler.worker import execute_crawl_run


def create_celery_app() -> Celery:
    settings = get_crawler_settings()
    app = Celery(
        "medibridge_crawler",
        broker=settings.redis_url,
        backend=settings.redis_url,
    )
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="Asia/Colombo",
        enable_utc=True,
        worker_prefetch_multiplier=1,
        worker_concurrency=1,
        worker_max_tasks_per_child=1,
    )
    return app


celery_app = create_celery_app()


@celery_app.task(name="crawler.health_ping")
def health_ping() -> str:
    return "pong"


@celery_app.task(name="crawler.run_crawl_run", bind=True)
def run_crawl_run(self: Any, crawl_run_id: str) -> dict[str, Any]:
    task_id = getattr(getattr(self, "request", None), "id", None)
    return execute_crawl_run(UUID(crawl_run_id), celery_task_id=task_id)
