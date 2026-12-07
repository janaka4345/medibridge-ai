from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from typing import Any

from scrapy.http import Response

from crawler.items import compute_raw_hash
from crawler.normalizers import (
    build_external_source_key,
    normalize_sri_lankan_doctor_name,
)
from crawler.scrapy_project.spiders.base import MediBridgeBaseSpider

NINEWELLS_CONSULTANTS_URL = "https://www.ninewellshospital.lk/consultants-visiting-ninewells/"
NINEWELLS_BOOKING_URL = "https://www.ninewellshospital.lk/appointment-booking/"

DEFAULT_EXCLUDED_SPECIALTY_HEADERS: frozenset[str] = frozenset(
    {
        "physiotherapist",
        "dietician",
        "nutritionist",
        "occupational therapist",
        "speech & language therapist",
        "breast feeding advisor",
    }
)


def _normalize_header(value: str) -> str:
    return " ".join(value.split()).strip().lower()


class NinewellsSpider(MediBridgeBaseSpider):
    """Static GET spider for Ninewells Hospital visiting consultants directory."""

    name = "ninewells"
    source_code = "ninewells"
    allowed_domains = ["ninewellshospital.lk", "www.ninewellshospital.lk"]
    live_start_urls = (NINEWELLS_CONSULTANTS_URL,)
    fixture_files = (("consultants-visiting-ninewells.html", NINEWELLS_CONSULTANTS_URL),)

    def __init__(
        self,
        *args: Any,
        excluded_specialty_headers: Iterable[str] | str | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        if excluded_specialty_headers is None:
            self.excluded_specialty_headers: frozenset[str] = DEFAULT_EXCLUDED_SPECIALTY_HEADERS
        elif isinstance(excluded_specialty_headers, str):
            self.excluded_specialty_headers = frozenset(
                _normalize_header(h) for h in excluded_specialty_headers.split(",") if h.strip()
            )
        else:
            self.excluded_specialty_headers = frozenset(
                _normalize_header(h) for h in excluded_specialty_headers if h.strip()
            )

    def parse(self, response: Response, **kwargs: Any) -> Iterator[dict[str, Any]]:
        _ = kwargs
        source_url = self.canonical_source_url(response)
        scraped_at = datetime.now(UTC)

        # Pair each div.ult_expheader with its sibling div.ult_exp_content ul li entries
        headers = response.css("div.ult_expheader")
        extracted: list[tuple[str, str]] = []

        for header_sel in headers:
            raw_header = " ".join(header_sel.css("::text").getall()).strip()
            header_clean = " ".join(raw_header.split())
            if not header_clean:
                continue

            content_sel = header_sel.xpath(
                "following-sibling::div[contains(@class, 'ult_exp_content')][1]"
            )
            li_entries = [
                " ".join(li.css("::text").getall()).strip() for li in content_sel.css("ul li")
            ]
            li_entries = [" ".join(entry.split()) for entry in li_entries if entry.strip()]

            if _normalize_header(header_clean) in self.excluded_specialty_headers:
                self.items_skipped_non_doctor += len(li_entries)
                continue

            for raw_name in li_entries:
                extracted.append((header_clean, raw_name))

        # Detect same-page normalized_name collisions across sections to disambiguate keys
        normalized_rows = [
            (header, raw_name, normalize_sri_lankan_doctor_name(raw_name))
            for header, raw_name in extracted
        ]
        name_counts: dict[str, int] = {}
        for _, _, norm in normalized_rows:
            name_counts[norm.normalized_name] = name_counts.get(norm.normalized_name, 0) + 1

        for specialty_header, raw_name, norm in normalized_rows:
            disambiguator = (
                specialty_header if name_counts.get(norm.normalized_name, 0) > 1 else None
            )
            external_key = build_external_source_key(
                profile_url=None,
                normalized_name=norm.normalized_name,
                disambiguator=disambiguator,
            )
            item: dict[str, Any] = {
                "source_code": self.source_code,
                "entity_type": "doctor_profile",
                "external_source_key": external_key,
                "source_url": source_url,
                "scraped_at": scraped_at,
                "raw_name": raw_name,
                "title": norm.title,
                "canonical_name": norm.canonical_name,
                "normalized_name": norm.normalized_name,
                "qualifications_raw": None,
                "qualifications_list": [],
                "raw_specialty_labels": [specialty_header],
                "hospital_name": "Ninewells Hospital",
                "branch_name": "Colombo 05",
                "photo_url": None,
                "booking_url": NINEWELLS_BOOKING_URL,
                "slmc_number": None,
            }
            item["raw_hash"] = compute_raw_hash(item)
            yield item
