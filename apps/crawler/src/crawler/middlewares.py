from urllib.parse import urlparse

from scrapy.exceptions import IgnoreRequest
from scrapy.http import Request
from scrapy.spiders import Spider

DENYLISTED_DOMAINS: frozenset[str] = frozenset(
    {
        "doc.lk",
        "frame.doc.lk",
        "echannelling.com",
        "hemashealth.com",
        "slmc.gov.lk",
    }
)


def is_denylisted_url(url: str) -> bool:
    hostname = (urlparse(url).hostname or "").lower().rstrip(".")
    if not hostname:
        return False
    return any(
        hostname == blocked or hostname.endswith(f".{blocked}") for blocked in DENYLISTED_DOMAINS
    )


class GlobalDomainDenylistMiddleware:
    """Unconditionally aborts requests targeting denylisted aggregator/registry domains."""

    def process_request(self, request: Request, spider: Spider) -> None:
        _ = spider
        if is_denylisted_url(request.url):
            raise IgnoreRequest(
                f"Request blocked by global denylisted domain policy: {request.url}"
            )
        return None
