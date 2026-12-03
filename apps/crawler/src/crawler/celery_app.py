from celery import Celery

from crawler.config import get_crawler_settings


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
    )
    return app


celery_app = create_celery_app()


@celery_app.task(name="crawler.health_ping")
def health_ping() -> str:
    return "pong"
