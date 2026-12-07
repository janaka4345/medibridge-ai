from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.normalizers import (
    NormalizedDoctorName,
    build_external_source_key,
    normalize_sri_lankan_doctor_name,
    tokenize_qualifications,
)
from crawler.scrapy_project.spiders.base import (
    MediBridgeBaseSpider,
    clean_text,
    resolve_safe_url,
)

DURDANS_RESIDENT_URL = "https://www.durdans.com/our-resident-consultants/"
DURDANS_DEFAULT_BOOKING_URL = "https://www.durdans.com/appointments/"


@dataclass(frozen=True, slots=True)
class _ParsedConsultantRow:
    raw_name: str
    normalized: NormalizedDoctorName
    profile_url: str | None
    qualifications_raw: str | None
    specialty_texts: list[str]
    photo_url: str | None
    booking_url: str | None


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
        name_counts: dict[str, int] = {}
        parsed_rows: list[_ParsedConsultantRow] = []

        for card in cards:
            raw_name = clean_text(" ".join(card.css(".consultant-name ::text").getall()))
            if not raw_name:
                continue

            profile_href = clean_text(card.css(".consultant-name a::attr(href)").get())
            profile_url = resolve_safe_url(source_url, profile_href, fallback=None)

            qualifications_raw = clean_text(
                " ".join(card.css(".consultant-qualifications ::text").getall())
            )
            specialty_texts = [
                text
                for raw in card.css(".consultant-specialty ::text").getall()
                if (text := clean_text(raw)) is not None
            ]
            photo_href = clean_text(card.css("img.consultant-photo::attr(src)").get())
            photo_url = resolve_safe_url(source_url, photo_href, fallback=None)

            booking_href = clean_text(card.css("a.consultant-booking::attr(href)").get())
            booking_url = resolve_safe_url(
                source_url, booking_href, fallback=DURDANS_DEFAULT_BOOKING_URL
            )

            norm = normalize_sri_lankan_doctor_name(raw_name)
            if not profile_url:
                name_counts[norm.normalized_name] = name_counts.get(norm.normalized_name, 0) + 1

            parsed_rows.append(
                _ParsedConsultantRow(
                    raw_name=raw_name,
                    normalized=norm,
                    profile_url=profile_url,
                    qualifications_raw=qualifications_raw,
                    specialty_texts=specialty_texts,
                    photo_url=photo_url,
                    booking_url=booking_url,
                )
            )

        for row in parsed_rows:
            disambiguator = (
                row.specialty_texts[0]
                if not row.profile_url
                and name_counts.get(row.normalized.normalized_name, 0) > 1
                and row.specialty_texts
                else None
            )
            external_key = build_external_source_key(
                profile_url=row.profile_url,
                normalized_name=row.normalized.normalized_name,
                disambiguator=disambiguator,
            )
            item: dict[str, Any] = {
                "source_code": self.source_code,
                "entity_type": "doctor_profile",
                "external_source_key": external_key,
                "source_url": row.profile_url or source_url,
                "scraped_at": scraped_at,
                "raw_name": row.raw_name,
                "title": row.normalized.title,
                "canonical_name": row.normalized.canonical_name,
                "normalized_name": row.normalized.normalized_name,
                "qualifications_raw": row.qualifications_raw,
                "qualifications_list": tokenize_qualifications(row.qualifications_raw),
                "raw_specialty_labels": row.specialty_texts,
                "hospital_name": "Durdans Hospital",
                "branch_name": "Colombo 03",
                "photo_url": row.photo_url,
                "booking_url": row.booking_url,
                "slmc_number": None,
            }
            item["raw_hash"] = compute_raw_hash(item)
            yield item
