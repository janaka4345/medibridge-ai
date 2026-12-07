from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.middlewares import is_denylisted_url
from crawler.normalizers import (
    build_external_source_key,
    normalize_sri_lankan_doctor_name,
    tokenize_qualifications,
)
from crawler.scrapy_project.spiders.base import MediBridgeBaseSpider

DURDANS_RESIDENT_URL = "https://www.durdans.com/our-resident-consultants/"
DURDANS_DEFAULT_BOOKING_URL = "https://www.durdans.com/appointments/"


def _clean_text(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = " ".join(value.split()).strip()
    return cleaned or None


class DurdansSpider(MediBridgeBaseSpider):
    """Static GET spider for Durdans Hospital resident consultants."""

    name = "durdans"
    source_code = "durdans"
    allowed_domains = ["durdans.com", "www.durdans.com"]
    live_start_urls = (DURDANS_RESIDENT_URL,)
    fixture_files = (("our-resident-consultants.html", DURDANS_RESIDENT_URL),)

    def parse(self, response: Response, **kwargs: Any) -> Iterator[dict[str, Any]]:
        _ = kwargs
        source_url = self.canonical_source_url(response)
        scraped_at = datetime.now(UTC)

        cards = response.css("article.consultant-card, div.consultant-card")
        # Pre-pass to detect same-page normalized_name collisions without dedicated profile URLs
        name_counts: dict[str, int] = {}
        parsed_rows: list[
            tuple[str, str | None, str | None, list[str], str | None, str | None]
        ] = []

        for card in cards:
            raw_name = _clean_text(" ".join(card.css(".consultant-name ::text").getall()))
            if not raw_name:
                continue

            profile_href = _clean_text(card.css(".consultant-name a::attr(href)").get())
            profile_url = (
                urljoin(source_url, profile_href)
                if profile_href and not is_denylisted_url(urljoin(source_url, profile_href))
                else None
            )

            qualifications_raw = _clean_text(
                " ".join(card.css(".consultant-qualifications ::text").getall())
            )
            specialty_texts = [
                text
                for raw in card.css(".consultant-specialty ::text").getall()
                if (text := _clean_text(raw)) is not None
            ]
            photo_href = _clean_text(card.css("img.consultant-photo::attr(src)").get())
            photo_url = urljoin(source_url, photo_href) if photo_href else None

            booking_href = _clean_text(card.css("a.consultant-booking::attr(href)").get())
            booking_candidate = (
                urljoin(source_url, booking_href) if booking_href else DURDANS_DEFAULT_BOOKING_URL
            )
            booking_url = (
                booking_candidate
                if not is_denylisted_url(booking_candidate)
                else DURDANS_DEFAULT_BOOKING_URL
            )

            norm = normalize_sri_lankan_doctor_name(raw_name)
            if not profile_url:
                name_counts[norm.normalized_name] = name_counts.get(norm.normalized_name, 0) + 1

            parsed_rows.append(
                (raw_name, profile_url, qualifications_raw, specialty_texts, photo_url, booking_url)
            )

        for (
            raw_name,
            profile_url,
            qualifications_raw,
            specialty_texts,
            photo_url,
            booking_url,
        ) in parsed_rows:
            norm = normalize_sri_lankan_doctor_name(raw_name)
            disambiguator = (
                specialty_texts[0]
                if not profile_url
                and name_counts.get(norm.normalized_name, 0) > 1
                and specialty_texts
                else None
            )
            external_key = build_external_source_key(
                profile_url=profile_url,
                normalized_name=norm.normalized_name,
                disambiguator=disambiguator,
            )
            item: dict[str, Any] = {
                "source_code": self.source_code,
                "entity_type": "doctor_profile",
                "external_source_key": external_key,
                "source_url": profile_url or source_url,
                "scraped_at": scraped_at,
                "raw_name": raw_name,
                "title": norm.title,
                "canonical_name": norm.canonical_name,
                "normalized_name": norm.normalized_name,
                "qualifications_raw": qualifications_raw,
                "qualifications_list": tokenize_qualifications(qualifications_raw),
                "raw_specialty_labels": specialty_texts,
                "hospital_name": "Durdans Hospital",
                "branch_name": "Colombo 03",
                "photo_url": photo_url,
                "booking_url": booking_url,
                "slmc_number": None,
            }
            item["raw_hash"] = compute_raw_hash(item)
            yield item
