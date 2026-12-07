from datetime import UTC, datetime

import pytest
from pydantic import TypeAdapter, ValidationError
from scrapy.exceptions import IgnoreRequest
from scrapy.http import Request

from crawler.drift_guard import DriftGuardConfig, evaluate_drift_guard
from crawler.items import DoctorProfileItem, HospitalBranchItem, StagedItemPayload
from crawler.middlewares import DENYLISTED_DOMAINS, GlobalDomainDenylistMiddleware
from crawler.normalizers import (
    build_external_source_key,
    normalize_sri_lankan_doctor_name,
    tokenize_qualifications,
)


def test_discriminated_staged_item_payload_validates_doctor_and_hospital() -> None:
    adapter = TypeAdapter(StagedItemPayload)

    doctor = adapter.validate_python(
        {
            "source_code": "durdans",
            "entity_type": "doctor_profile",
            "external_source_key": "w-sunil-fernando",
            "source_url": "https://www.durdans.com/our-resident-consultants/",
            "scraped_at": datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
            "raw_hash": "a" * 64,
            "raw_name": "Dr. W. SUNIL FERNANDO",
            "title": "Dr.",
            "canonical_name": "W. Sunil Fernando",
            "normalized_name": "w sunil fernando",
            "qualifications_raw": "MBBS (Colombo), MD, FRCS",
            "qualifications_list": ["MBBS", "MD", "FRCS"],
            "raw_specialty_labels": ["Cardiologist"],
            "hospital_name": "Durdans Hospital",
            "branch_name": "Colombo 03",
            "photo_url": None,
            "booking_url": "https://www.durdans.com/appointments/",
            "slmc_number": None,
        }
    )
    assert isinstance(doctor, DoctorProfileItem)
    assert doctor.entity_type == "doctor_profile"

    hospital = adapter.validate_python(
        {
            "source_code": "asiri",
            "entity_type": "hospital_branch",
            "external_source_key": "asiri-central",
            "source_url": "https://asirihealth.com/central-home",
            "scraped_at": datetime(2026, 12, 6, 12, 0, tzinfo=UTC),
            "raw_hash": "b" * 64,
            "hospital_name": "Asiri Central Hospital",
            "branch_name": "Central",
            "address": "114 Norris Canal Rd, Colombo 10",
            "city": "Colombo",
            "district": "Colombo",
            "phone": "+94 11 466 5500",
            "website_url": "https://asirihealth.com/central-home",
            "default_booking_url": "https://asirihealth.com/doctor-appointment",
            "centres_of_excellence": ["Heart Centre", "Brain & Spine"],
        }
    )
    assert isinstance(hospital, HospitalBranchItem)
    assert hospital.entity_type == "hospital_branch"

    with pytest.raises(ValidationError):
        adapter.validate_python({"entity_type": "unknown_type"})


@pytest.mark.parametrize(
    ("raw", "expected_title", "expected_canonical", "expected_norm"),
    [
        ("Dr. W. SUNIL FERNANDO", "Dr.", "W. Sunil Fernando", "w sunil fernando"),
        (
            "Dr. D.C.J. WICKRAMARACHCHI",
            "Dr.",
            "D.C.J. Wickramarachchi",
            "d c j wickramarachchi",
        ),
        ("Dr. R HATHTHOTUWA", "Dr.", "R. Haththotuwa", "r haththotuwa"),
        ("Prof. (Mrs.) ANOMA PERERA", "Prof. (Mrs.)", "Anoma Perera", "anoma perera"),
        ("Dr.(Mrs.) SHANTHI DE SILVA", "Dr. (Mrs.)", "Shanthi De Silva", "shanthi de silva"),
        ("Dr. (Ms.) K.M. JAYASINGHE", "Dr. (Ms.)", "K.M. Jayasinghe", "k m jayasinghe"),
        ("Dr. (Miss) N. BANDARA", "Dr. (Miss)", "N. Bandara", "n bandara"),
    ],
)
def test_sri_lankan_doctor_name_normalizer(
    raw: str, expected_title: str, expected_canonical: str, expected_norm: str
) -> None:
    parsed = normalize_sri_lankan_doctor_name(raw)
    assert parsed.title == expected_title
    assert parsed.canonical_name == expected_canonical
    assert parsed.normalized_name == expected_norm


def test_qualification_tokenizer_and_deterministic_external_source_key() -> None:
    tokens = tokenize_qualifications("MBBS (Colombo), MD (Med), FRCS (Edin), M.Ch")
    assert tokens == ["MBBS", "MD", "FRCS", "M.Ch"]

    key_from_url = build_external_source_key(
        profile_url="https://www.durdans.com/doctors/dr-w-sunil-fernando/?ref=nav",
        normalized_name="w sunil fernando",
    )
    assert key_from_url == "dr-w-sunil-fernando"

    key_from_name = build_external_source_key(
        profile_url=None,
        normalized_name="w sunil fernando",
    )
    assert key_from_name == "w-sunil-fernando"

    key_disambiguated = build_external_source_key(
        profile_url=None,
        normalized_name="w sunil fernando",
        disambiguator="Cardiology & Heart",
    )
    assert key_disambiguated == "w-sunil-fernando--cardiology-heart"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.doc.lk/channel/123",
        "https://frame.doc.lk/widget",
        "https://www.echannelling.com/doctors",
        "https://hemashealth.com/consultants",
        "https://slmc.gov.lk/registry",
    ],
)
def test_global_domain_denylist_middleware_blocks_forbidden_domains(url: str) -> None:
    middleware = GlobalDomainDenylistMiddleware()
    assert "doc.lk" in DENYLISTED_DOMAINS
    with pytest.raises(IgnoreRequest, match="denylisted"):
        middleware.process_request(Request(url), spider=None)  # type: ignore[arg-type]


def test_global_domain_denylist_middleware_allows_first_party_hospital_urls() -> None:
    middleware = GlobalDomainDenylistMiddleware()
    assert (
        middleware.process_request(
            Request("https://www.durdans.com/our-resident-consultants/"),
            spider=None,  # type: ignore[arg-type]
        )
        is None
    )


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example.com/doctors",
        "https://www.lankahospitals.com/consultants",
        "https://odoc.life/doctors",
    ],
)
def test_global_domain_denylist_middleware_blocks_non_allowlisted_hosts(url: str) -> None:
    middleware = GlobalDomainDenylistMiddleware()
    with pytest.raises(IgnoreRequest, match="not allowlisted"):
        middleware.process_request(Request(url), spider=None)  # type: ignore[arg-type]


def test_global_domain_denylist_middleware_respects_spider_allowed_domains_and_file_mode() -> None:
    class DummySpider:
        allowed_domains = ["durdans.com"]
        crawl_mode = "live"

    middleware = GlobalDomainDenylistMiddleware()
    assert (
        middleware.process_request(
            Request("https://www.durdans.com/our-resident-consultants/"),
            spider=DummySpider(),  # type: ignore[arg-type]
        )
        is None
    )
    # Cross-hospital request not in this spider's allowed_domains must be blocked
    with pytest.raises(IgnoreRequest, match="not allowlisted"):
        middleware.process_request(
            Request("https://asirihealth.com/contact-us"),
            spider=DummySpider(),  # type: ignore[arg-type]
        )
    # file:// is blocked in live mode
    with pytest.raises(IgnoreRequest, match="file://"):
        middleware.process_request(
            Request("file:///tmp/fixture.html"),
            spider=DummySpider(),  # type: ignore[arg-type]
        )
    # file:// is allowed in fixture mode
    DummySpider.crawl_mode = "fixture"
    assert (
        middleware.process_request(
            Request("file:///tmp/fixture.html"),
            spider=DummySpider(),  # type: ignore[arg-type]
        )
        is None
    )

    # Misconfigured spider.allowed_domains cannot expand beyond ALLOWLISTED_V1_DOMAINS
    class MisconfiguredSpider:
        allowed_domains = ["evil.example.com", "durdans.com"]
        crawl_mode = "live"

    with pytest.raises(IgnoreRequest, match="not allowlisted"):
        middleware.process_request(
            Request("https://evil.example.com/doctors"),
            spider=MisconfiguredSpider(),  # type: ignore[arg-type]
        )


def test_drift_guard_trips_on_zero_items_50pct_drop_or_20pct_invalid() -> None:
    # 1. Zero scraped items
    res_zero = evaluate_drift_guard(
        items_scraped=0,
        items_invalid=0,
        previous_items_scraped=50,
    )
    assert res_zero.tripped is True
    assert res_zero.reason == "zero_items_scraped"

    # 2. >50% drop vs previous successful live run
    res_drop = evaluate_drift_guard(
        items_scraped=20,
        items_invalid=0,
        previous_items_scraped=100,
    )
    assert res_drop.tripped is True
    assert res_drop.reason == "volume_drop_exceeded"

    # 3. >20% invalid items
    res_invalid = evaluate_drift_guard(
        items_scraped=10,
        items_invalid=3,
        previous_items_scraped=10,
        config=DriftGuardConfig(),
    )
    assert res_invalid.tripped is True
    assert res_invalid.reason == "invalid_ratio_exceeded"

    # 4. Healthy run passes
    res_ok = evaluate_drift_guard(
        items_scraped=90,
        items_invalid=2,
        previous_items_scraped=100,
    )
    assert res_ok.tripped is False
    assert res_ok.reason is None


def test_strict_tls_pinned_ca_bundle_merges_system_and_pinned_certs(tmp_path) -> None:
    from datetime import timedelta

    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    from crawler.tls import PinnedCABundleContextFactory, load_merged_trust_certificates

    # Generate a synthetic intermediate CA cert in PEM format (offline, no sockets)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "Nawaloka Synthetic Intermediate CA")]
    )
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=30))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    pinned_pem = tmp_path / "nawaloka_ca.pem"
    pinned_pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    base_certs = load_merged_trust_certificates(pinned_ca_path=None)
    merged_certs = load_merged_trust_certificates(pinned_ca_path=pinned_pem)
    assert len(merged_certs) == len(base_certs) + 1

    factory = PinnedCABundleContextFactory(pinned_ca_path=pinned_pem)
    tls_options = factory.creatorForNetloc(b"www.nawaloka.com", 443)
    assert tls_options._hostname == "www.nawaloka.com"
