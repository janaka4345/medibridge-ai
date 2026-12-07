import base64
import json
from uuid import UUID, uuid4

from redis.asyncio import Redis

from app.modules.ingestion.application.ports import CrawlDispatcher


class RedisCeleryCrawlDispatcher(CrawlDispatcher):
    """Pushes a Celery v2 JSON task message onto the Redis broker queue."""

    def __init__(self, redis_url: str, *, queue_name: str = "celery") -> None:
        self._redis_url = redis_url
        self._queue_name = queue_name

    async def dispatch_crawl_run(self, crawl_run_id: UUID) -> str:
        task_id = str(uuid4())
        body_payload = json.dumps(
            [
                [str(crawl_run_id)],
                {},
                {"callbacks": None, "errbacks": None, "chain": None, "chord": None},
            ]
        ).encode("utf-8")
        envelope = {
            "body": base64.b64encode(body_payload).decode("ascii"),
            "content-encoding": "utf-8",
            "content-type": "application/json",
            "headers": {
                "lang": "py",
                "task": "crawler.run_crawl_run",
                "id": task_id,
                "root_id": task_id,
                "parent_id": None,
                "group": None,
            },
            "properties": {
                "correlation_id": task_id,
                "reply_to": "",
                "delivery_mode": 2,
                "delivery_info": {"exchange": "", "routing_key": self._queue_name},
                "priority": 0,
                "body_encoding": "base64",
                "delivery_tag": str(uuid4()),
            },
        }
        client = Redis.from_url(self._redis_url)
        try:
            await client.lpush(self._queue_name, json.dumps(envelope))  # type: ignore[misc]
        finally:
            await client.aclose()
        return task_id
