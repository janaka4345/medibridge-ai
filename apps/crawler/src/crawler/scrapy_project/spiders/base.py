from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from scrapy.http import HtmlResponse, Request, Response
from scrapy.spiders import Spider

from crawler.config import get_crawler_settings
from crawler.middlewares import is_denylisted_url


def clean_text(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


def resolve_safe_url(base_url: str, href: str | None, *, fallback: str | None) -> str | None:
    if not href:
        return fallback
    candidate = urljoin(base_url, href)
    return fallback if is_denylisted_url(candidate) else candidate


class MediBridgeBaseSpider(Spider):
    """Base Scrapy spider enforcing fixture-mode environment guards and run provenance."""

    crawl_run_id: str | None = None
    source_id: str | None = None
    source_code: str = ""
    crawl_mode: str = "fixture"
    items_skipped_non_doctor: int = 0
    live_start_urls: tuple[str, ...] = ()
    fixture_files: tuple[tuple[str, str], ...] = ()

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
        crawler_root = Path(__file__).resolve().parents[4]
        return crawler_root / "fixtures" / self.source_code

    def canonical_source_url(self, response: Response) -> str:
        if response.request is not None:
            canonical = response.meta.get("canonical_source_url")
            if isinstance(canonical, str) and canonical.strip():
                return canonical.strip()
        return str(response.url)

    def make_fixture_response(
        self, filename: str, canonical_url: str | None = None
    ) -> HtmlResponse:
        path = self.fixture_dir() / filename
        if not path.is_file():
            raise FileNotFoundError(f"Fixture HTML file not found: {path}")
        url = canonical_url or (self.live_start_urls[0] if self.live_start_urls else path.as_uri())
        return HtmlResponse(
            url=url,
            body=path.read_bytes(),
            encoding="utf-8",
            request=Request(url=url, meta={"canonical_source_url": url}),
        )

    def build_start_requests(self) -> list[Request]:
        if self.crawl_mode == "fixture":
            requests: list[Request] = []
            for filename, canonical_url in self.fixture_files:
                path = self.fixture_dir() / filename
                if not path.is_file():
                    raise FileNotFoundError(f"Fixture HTML file not found: {path}")
                requests.append(
                    Request(
                        url=path.as_uri(),
                        callback=self.parse,
                        meta={"canonical_source_url": canonical_url},
                        dont_filter=True,
                    )
                )
            return requests

        return [Request(url=url, callback=self.parse) for url in self.live_start_urls]

    async def start(self) -> AsyncIterator[Request]:
        for req in self.build_start_requests():
            yield req
