from pathlib import Path
from typing import Any

from scrapy.spiders import Spider

from crawler.config import get_crawler_settings


class MediBridgeBaseSpider(Spider):
    """Base Scrapy spider enforcing fixture-mode environment guards and run provenance."""

    crawl_run_id: str | None = None
    source_id: str | None = None
    source_code: str = ""
    crawl_mode: str = "fixture"
    items_skipped_non_doctor: int = 0

    def __init__(
        self,
        *args: Any,
        crawl_run_id: str | None = None,
        source_id: str | None = None,
        source_code: str | None = None,
        crawl_mode: str = "fixture",
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.crawl_run_id = crawl_run_id
        self.source_id = source_id
        if source_code:
            self.source_code = source_code
        self.crawl_mode = crawl_mode
        self.items_skipped_non_doctor = 0

        if self.crawl_mode == "fixture":
            settings = get_crawler_settings()
            if settings.app_env not in ("local", "dev", "test"):
                raise RuntimeError(
                    f"Fixture crawl mode is forbidden in app_env='{settings.app_env}'"
                )

    def fixture_dir(self) -> Path:
        crawler_root = Path(__file__).resolve().parents[3]
        return crawler_root / "fixtures" / self.source_code
