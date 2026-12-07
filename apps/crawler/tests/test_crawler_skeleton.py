import socket

import pytest
from pytest_socket import SocketBlockedError

from crawler.celery_app import celery_app, health_ping
from crawler.scrapy_project import settings as scrapy_settings


def test_celery_app_configured_for_medibridge_crawler() -> None:
    assert celery_app.main == "medibridge_crawler"
    assert celery_app.conf.task_serializer == "json"
    assert health_ping() == "pong"


def test_scrapy_project_enforces_polite_crawling_defaults() -> None:
    assert scrapy_settings.BOT_NAME == "medibridge_crawler"
    assert scrapy_settings.ROBOTSTXT_OBEY is False
    assert scrapy_settings.DOWNLOAD_DELAY >= 2.0
    assert scrapy_settings.CONCURRENT_REQUESTS_PER_DOMAIN == 1
    assert scrapy_settings.AUTOTHROTTLE_ENABLED is True
    assert scrapy_settings.SPIDER_MODULES == ["crawler.scrapy_project.spiders"]


def test_network_sockets_are_disabled_in_crawler_tests() -> None:
    with pytest.raises(SocketBlockedError):
        socket.create_connection(("example.com", 80), timeout=1)
