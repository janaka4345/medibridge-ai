from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.normalizers import slugify
from crawler.scrapy_project.spiders.base import (
    MediBridgeBaseSpider,
    clean_text,
    resolve_safe_url,
)

ASIRI_CONTACT_URL = "https://asirihealth.com/contact-us"
ASIRI_BRANCH_URLS: tuple[str, ...] = (
    "https://asirihealth.com/central-home",
    "https://asirihealth.com/surgical-home",
    "https://asirihealth.com/medical-home",
    "https://asirihealth.com/kandy-home",
    "https://asirihealth.com/galle-home",
    "https://asirihealth.com/matara-home",
)
ASIRI_DEFAULT_BOOKING_URL = "https://asirihealth.com/doctor-appointment"


def _derive_asiri_branch_key(
    *, data_slug: str | None, website_url: str | None, branch_name: str
) -> str:
    if data_slug:
        cleaned = slugify(data_slug)
        if cleaned:
            return cleaned
    if website_url:
        segments = [seg for seg in urlparse(website_url).path.split("/") if seg]
        if segments:
            seg = slugify(segments[-1])
            if seg.endswith("-home"):
                seg = seg[: -len("-home")]
            if seg:
                return seg if seg.startswith("asiri-") else f"asiri-{seg}"
    return f"asiri-{slugify(branch_name)}"


class AsiriSpider(MediBridgeBaseSpider):
    """Static GET spider for Asiri Health hospital branch metadata (excludes frame.doc.lk)."""

    name = "asiri"
    source_code = "asiri"
    allowed_domains = ["asirihealth.com", "www.asirihealth.com"]
    live_start_urls = (ASIRI_CONTACT_URL, *ASIRI_BRANCH_URLS)
    fixture_files = (("contact-us.html", ASIRI_CONTACT_URL),)

    def parse(self, response: Response, **kwargs: Any) -> Iterator[dict[str, Any]]:
        _ = kwargs
        source_url = self.canonical_source_url(response)
        scraped_at = datetime.now(UTC)

        for card in response.css("div.branch-card, article.branch-card"):
            hospital_name = clean_text(" ".join(card.css(".branch-hospital-name ::text").getall()))
            branch_name = clean_text(" ".join(card.css(".branch-name ::text").getall()))
            if not hospital_name or not branch_name:
                continue

            address = clean_text(" ".join(card.css(".branch-address ::text").getall()))
            city = clean_text(" ".join(card.css(".branch-city ::text").getall()))
            district = clean_text(" ".join(card.css(".branch-district ::text").getall()))
            phone = clean_text(" ".join(card.css(".branch-phone ::text").getall()))

            link_href = clean_text(card.css("a.branch-link::attr(href)").get())
            website_url = resolve_safe_url(source_url, link_href, fallback=source_url) or source_url

            booking_href = clean_text(card.css("a.branch-booking::attr(href)").get())
            default_booking_url = resolve_safe_url(
                source_url, booking_href, fallback=ASIRI_DEFAULT_BOOKING_URL
            )

            centres = [
                text
                for raw in card.css("ul.centres-list li ::text").getall()
                if (text := clean_text(raw)) is not None
            ]

            external_key = _derive_asiri_branch_key(
                data_slug=clean_text(card.attrib.get("data-branch-slug")),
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
