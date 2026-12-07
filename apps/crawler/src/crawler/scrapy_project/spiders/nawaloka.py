from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlparse

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.middlewares import is_denylisted_url
from crawler.normalizers import slugify
from crawler.scrapy_project.spiders.base import MediBridgeBaseSpider

NAWALOKA_HOME_URL = "https://www.nawaloka.com/"
NAWALOKA_DEFAULT_BOOKING_URL = "https://www.nawaloka.com/channeling"


def _clean_text(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


def _derive_nawaloka_branch_key(*, website_url: str | None, branch_name: str) -> str:
    if website_url:
        segments = [seg for seg in urlparse(website_url).path.split("/") if seg]
        if segments:
            candidate = slugify(segments[-1])
            if candidate:
                return candidate
    return f"nawaloka-{slugify(branch_name)}"


class NawalokaSpider(MediBridgeBaseSpider):
    """Strict-TLS spider for Nawaloka Hospitals branch metadata.

    Seeded as legal_clearance_status='pending_review' by default; uses
    PinnedCABundleContextFactory (merges apps/crawler/certs/nawaloka_ca.pem with
    system CAs while preserving full TLS chain, hostname, and expiry verification).
    """

    name = "nawaloka"
    source_code = "nawaloka"
    allowed_domains = ["nawaloka.com", "www.nawaloka.com"]
    live_start_urls = (NAWALOKA_HOME_URL,)
    fixture_files = (("index.html", NAWALOKA_HOME_URL),)

    custom_settings = {
        "DOWNLOADER_CLIENTCONTEXTFACTORY": "crawler.tls.PinnedCABundleContextFactory",
        "PINNED_CA_BUNDLE_PATH": "certs/nawaloka_ca.pem",
    }

    def parse(self, response: Response, **kwargs: Any) -> Iterator[dict[str, Any]]:
        _ = kwargs
        source_url = self.canonical_source_url(response)
        scraped_at = datetime.now(UTC)

        for card in response.css("div.hospital-branch-card, article.hospital-branch-card"):
            hospital_name = _clean_text(" ".join(card.css(".hospital-name ::text").getall()))
            branch_name = _clean_text(" ".join(card.css(".branch-name ::text").getall()))
            if not hospital_name or not branch_name:
                continue

            address = _clean_text(" ".join(card.css(".branch-address ::text").getall()))
            city = _clean_text(" ".join(card.css(".branch-city ::text").getall()))
            district = _clean_text(" ".join(card.css(".branch-district ::text").getall()))
            phone = _clean_text(" ".join(card.css(".branch-phone ::text").getall()))

            url_href = _clean_text(card.css("a.branch-url::attr(href)").get())
            website_candidate = urljoin(source_url, url_href) if url_href else source_url
            website_url = (
                website_candidate if not is_denylisted_url(website_candidate) else source_url
            )

            booking_href = _clean_text(card.css("a.branch-booking::attr(href)").get())
            booking_candidate = (
                urljoin(source_url, booking_href) if booking_href else NAWALOKA_DEFAULT_BOOKING_URL
            )
            default_booking_url = (
                booking_candidate
                if not is_denylisted_url(booking_candidate)
                else NAWALOKA_DEFAULT_BOOKING_URL
            )

            centres = [
                text
                for raw in card.css("ul.centres-of-excellence li ::text").getall()
                if (text := _clean_text(raw)) is not None
            ]

            external_key = _derive_nawaloka_branch_key(
                website_url=website_url,
                branch_name=branch_name,
            )

            item: dict[str, Any] = {
                "source_code": self.source_code,
                "entity_type": "hospital_branch",
                "external_source_key": external_key,
                "source_url": website_url,
                "scraped_at": scraped_at,
                "hospital_name": hospital_name,
                "branch_name": branch_name,
                "address": address,
                "city": city,
                "district": district,
                "phone": phone,
                "website_url": website_url,
                "default_booking_url": default_booking_url,
                "centres_of_excellence": centres,
            }
            item["raw_hash"] = compute_raw_hash(item)
            yield item
