"""Strict TLS helpers supporting optional per-source pinned intermediate CA bundles.

Never disables TLS verification (verify=False is prohibited per ADR-0004 / Ticket 13).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import certifi
from twisted.internet.ssl import Certificate, optionsForClientTLS, trustRootFromCertificates
from twisted.web.iweb import IPolicyForHTTPS
from zope.interface import implementer

_PEM_CERT_RE = re.compile(
    rb"-----BEGIN CERTIFICATE-----\s+.*?-----END CERTIFICATE-----",
    flags=re.DOTALL,
)


def _load_pem_certificates(path: Path) -> list[Certificate]:
    raw = path.read_bytes()
    blocks = _PEM_CERT_RE.findall(raw)
    if not blocks:
        raise ValueError(f"No valid PEM certificates found in CA bundle: {path}")
    return [Certificate.loadPEM(block.decode("ascii")) for block in blocks]


def load_merged_trust_certificates(pinned_ca_path: Path | str | None = None) -> list[Certificate]:
    """Load system/certifi CA roots merged with an optional pinned intermediate CA bundle."""
    certs = _load_pem_certificates(Path(certifi.where()))
    if pinned_ca_path is not None:
        ca_path = Path(pinned_ca_path)
        if not ca_path.is_file():
            raise FileNotFoundError(f"Pinned CA bundle not found: {ca_path}")
        certs.extend(_load_pem_certificates(ca_path))
    return certs


def resolve_default_pinned_ca_path(filename: str) -> Path | None:
    """Return apps/crawler/certs/<filename> if present, else None (strict system CAs only)."""
    crawler_root = Path(__file__).resolve().parents[2]
    candidate = crawler_root / "certs" / filename
    return candidate if candidate.is_file() else None


@implementer(IPolicyForHTTPS)
class PinnedCABundleContextFactory:
    """Scrapy/Twisted HTTPS policy enforcing strict TLS with optional pinned intermediate CAs."""

    def __init__(self, pinned_ca_path: Path | str | None = None) -> None:
        self._pinned_ca_path = Path(pinned_ca_path) if pinned_ca_path is not None else None
        certs = load_merged_trust_certificates(self._pinned_ca_path)
        self._trust_root: Any = trustRootFromCertificates(certs)

    @classmethod
    def from_settings(
        cls, settings: Any, *_args: Any, **_kwargs: Any
    ) -> PinnedCABundleContextFactory:
        ca_setting = settings.get("PINNED_CA_BUNDLE_PATH")
        ca_path: Path | None = None
        if ca_setting:
            candidate = Path(str(ca_setting))
            if not candidate.is_absolute():
                crawler_root = Path(__file__).resolve().parents[2]
                candidate = crawler_root / candidate
            if candidate.is_file():
                ca_path = candidate
        return cls(pinned_ca_path=ca_path)

    def creatorForNetloc(self, hostname: bytes, port: int) -> Any:
        _ = port
        return optionsForClientTLS(
            hostname=hostname.decode("ascii"),
            trustRoot=self._trust_root,
        )
