from collections.abc import Iterable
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

ALLOWLISTED_V1_DOMAINS: frozenset[str] = frozenset(
    {
        "durdans.com",
        "ninewellshospital.lk",
        "asirihealth.com",
        "nawaloka.com",
    }
)


def _matches_domain(hostname: str, domains: Iterable[str]) -> bool:
    return any(hostname == d or hostname.endswith(f".{d}") for d in domains)


def is_denylisted_url(url: str) -> bool:
    hostname = (urlparse(url).hostname or "").lower().rstrip(".")
    if not hostname:
        return False
    return _matches_domain(hostname, DENYLISTED_DOMAINS)


def is_allowlisted_url(url: str, allowed_domains: Iterable[str] | None = None) -> bool:
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        return False
    if _matches_domain(hostname, DENYLISTED_DOMAINS):
        return False
    # Global hardcoded v1 allowlist is always enforced; spider.allowed_domains can only narrow it.
    if not _matches_domain(hostname, ALLOWLISTED_V1_DOMAINS):
        return False
    if allowed_domains:
        spider_domains = tuple(d.lower().rstrip(".") for d in allowed_domains if d)
        if spider_domains and not _matches_domain(hostname, spider_domains):
            return False
    return True


class GlobalDomainDenylistMiddleware:
    """Unconditionally aborts denylisted aggregator/registry domains and non-allowlisted hosts."""

    def process_request(self, request: Request, spider: Spider) -> None:
        parsed = urlparse(request.url)
        scheme = parsed.scheme.lower()
        if scheme == "file":
            crawl_mode = (
                str(getattr(spider, "crawl_mode", "live")) if spider is not None else "live"
            )
            if crawl_mode != "fixture":
                raise IgnoreRequest(
                    "Request blocked: file:// URLs are only permitted in fixture mode: "
                    f"{request.url}"
                )
            return None

        if is_denylisted_url(request.url):
            raise IgnoreRequest(
                f"Request blocked by global denylisted domain policy: {request.url}"
            )

        spider_allowed = getattr(spider, "allowed_domains", None) if spider is not None else None
        if not is_allowlisted_url(request.url, allowed_domains=spider_allowed):
            raise IgnoreRequest(f"Request blocked because host is not allowlisted: {request.url}")
        return None
