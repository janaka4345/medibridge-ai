import re
from dataclasses import dataclass
from urllib.parse import urlparse

_HONORIFIC_RE = re.compile(
    r"^(?P<prefix>(?:(?:dr|prof|professor|mr|mrs|ms|miss|vidya\s+jyothi|deshamanya)\.?\s*|\((?:mrs|ms|mr|miss|dr)\.?\)\s*)+)",
    flags=re.IGNORECASE,
)
_INITIAL_CHAIN_RE = re.compile(r"^(?:[A-Za-z]\.){2,}$")
_SINGLE_INITIAL_RE = re.compile(r"^[A-Za-z]\.?$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9\s]+")
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_WHITESPACE_RE = re.compile(r"\s+")

_QUALIFICATION_PATTERN = re.compile(
    r"\b(MBBS|MD|MS|FRCS|MRCP|MRCOG|FRCP|FRCOG|DNB|M\.?Ch|DM|BDS|MDS|DCH|DLO|DO|DGO|DPM|PhD|MSc|FCPS|FACS|FACC|FACP|MRCS|MCPS|LRCP|MRCGP)\b",
    flags=re.IGNORECASE,
)

_CANONICAL_QUALIFICATIONS = {
    "m.ch": "M.Ch",
    "mch": "M.Ch",
    "phd": "PhD",
    "msc": "MSc",
}


@dataclass(frozen=True, slots=True)
class NormalizedDoctorName:
    title: str | None
    canonical_name: str
    normalized_name: str


def _format_honorific(raw_prefix: str) -> str:
    spaced = raw_prefix.replace("(", " (")
    cleaned = _WHITESPACE_RE.sub(" ", spaced.strip())
    tokens: list[str] = []
    for tok in cleaned.split(" "):
        low = tok.lower()
        if low in {"dr", "dr."}:
            tokens.append("Dr.")
        elif low in {"prof", "prof.", "professor"}:
            tokens.append("Prof.")
        elif low in {"(mrs)", "(mrs.)"}:
            tokens.append("(Mrs.)")
        elif low in {"(ms)", "(ms.)"}:
            tokens.append("(Ms.)")
        elif low in {"(miss)", "(miss.)"}:
            tokens.append("(Miss)")
        elif low in {"(mr)", "(mr.)"}:
            tokens.append("(Mr.)")
        elif low in {"mrs", "mrs."}:
            tokens.append("Mrs.")
        elif low in {"ms", "ms."}:
            tokens.append("Ms.")
        elif low in {"mr", "mr."}:
            tokens.append("Mr.")
        else:
            tokens.append(tok.title())
    return " ".join(tokens)


def _format_name_token(token: str) -> str:
    if _INITIAL_CHAIN_RE.match(token):
        return token.upper()
    if _SINGLE_INITIAL_RE.match(token):
        return f"{token[0].upper()}."
    if "-" in token:
        return "-".join(part.capitalize() for part in token.split("-") if part)
    return token.capitalize()


def normalize_sri_lankan_doctor_name(raw_name: str) -> NormalizedDoctorName:
    """Parse Sri Lankan medical honorifics and normalize ALL-CAPS / initial-heavy names."""
    cleaned = _WHITESPACE_RE.sub(" ", raw_name.strip())
    title: str | None = None
    match = _HONORIFIC_RE.match(cleaned)
    if match:
        prefix = match.group("prefix")
        title = _format_honorific(prefix)
        remainder = cleaned[match.end() :].strip()
    else:
        remainder = cleaned

    tokens = [tok for tok in remainder.split(" ") if tok]
    canonical_tokens = [_format_name_token(tok) for tok in tokens]
    canonical_name = " ".join(canonical_tokens) if canonical_tokens else cleaned

    norm_raw = _NON_ALNUM_RE.sub(" ", canonical_name.lower())
    normalized_name = _WHITESPACE_RE.sub(" ", norm_raw).strip()

    return NormalizedDoctorName(
        title=title,
        canonical_name=canonical_name,
        normalized_name=normalized_name,
    )


def tokenize_qualifications(qualifications_raw: str | None) -> list[str]:
    """Extract canonicalized medical qualification tokens in order of appearance."""
    if not qualifications_raw:
        return []
    seen: set[str] = set()
    result: list[str] = []
    for match in _QUALIFICATION_PATTERN.finditer(qualifications_raw):
        raw_tok = match.group(1)
        canonical = _CANONICAL_QUALIFICATIONS.get(raw_tok.lower(), raw_tok.upper())
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


def slugify(value: str) -> str:
    return _SLUG_RE.sub("-", value.strip().lower()).strip("-")


def build_external_source_key(
    *,
    profile_url: str | None,
    normalized_name: str,
    disambiguator: str | None = None,
) -> str:
    """Build a deterministic external_source_key from profile URL path or normalized name."""
    if profile_url:
        parsed = urlparse(profile_url)
        segments = [seg for seg in parsed.path.split("/") if seg]
        if segments:
            candidate = slugify(segments[-1])
            if candidate:
                return candidate

    base_slug = slugify(normalized_name)
    if disambiguator:
        extra = slugify(disambiguator)
        if extra:
            return f"{base_slug}--{extra}"
    return base_slug
