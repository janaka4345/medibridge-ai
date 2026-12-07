from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin, urlparse

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.middlewares import is_denylisted_url
from crawler.normalizers import slugify
from crawler.scrapy_project.spiders.base import MediBridgeBaseSpider

ASIRI_CONTACT_URL = "https://asirihealth.com/contact-us"
ASIRI_DEFAULT_BOOKING_URL = "https://asirihealth.com/doctor-appointment"


def _clean_text(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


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
    live_start_urls = (ASIRI_CONTACT_URL,)
    fixture_files = (("contact-us.html", ASIRI_CONTACT_URL),)

    def parse(self, response: Response, **kwargs: Any) -> Iterator[dict[str, Any]]:
        _ = kwargs
        source_url = self.canonical_source_url(response)
        scraped_at = datetime.now(UTC)

        for card in response.css("div.branch-card, article.branch-card"):
            hospital_name = _clean_text(" ".join(card.css(".branch-hospital-name ::text").getall()))
            branch_name = _clean_text(" ".join(card.css(".branch-name ::text").getall()))
            if not hospital_name or not branch_name:
                continue

            address = _clean_text(" ".join(card.css(".branch-address ::text").getall()))
            city = _clean_text(" ".join(card.css(".branch-city ::text").getall()))
            district = _clean_text(" ".join(card.css(".branch-district ::text").getall()))
            phone = _clean_text(" ".join(card.css(".branch-phone ::text").getall()))

            link_href = _clean_text(card.css("a.branch-link::attr(href)").get())
            website_candidate = urljoin(source_url, link_href) if link_href else source_url
            website_url = (
                website_candidate if not is_denylisted_url(website_candidate) else source_url
            )

            booking_href = _clean_text(card.css("a.branch-booking::attr(href)").get())
            booking_candidate = (
                urljoin(source_url, booking_href) if booking_href else ASIRI_DEFAULT_BOOKING_URL
            )
            default_booking_url = (
                booking_candidate
                if not is_denylisted_url(booking_candidate)
                else ASIRI_DEFAULT_BOOKING_URL
            )

            centres = [
                text
                for raw in card.css("ul.centres-list li ::text").getall()
                if (text := _clean_text(raw)) is not None
            ]

            external_key = _derive_asiri_branch_key(
                data_slug=_clean_text(card.attrib.get("data-branch-slug")),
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
