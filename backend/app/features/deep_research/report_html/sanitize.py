"""Allowlist sanitizer for model-emitted research section HTML."""

from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import urlparse

from app.features.deep_research.report_html.escape import escape_attr, escape_text

ALLOWED_TAGS = frozenset(
    {
        "h2",
        "h3",
        "h4",
        "p",
        "ul",
        "ol",
        "li",
        "table",
        "thead",
        "tbody",
        "tr",
        "th",
        "td",
        "blockquote",
        "a",
        "code",
        "pre",
        "strong",
        "em",
        "figure",
        "figcaption",
        "hr",
    }
)
ALLOWED_CLASSES = frozenset({"callout", "source-list"})
VOID_TAGS = frozenset({"hr"})


def _safe_href(value: str) -> str | None:
    raw = value.strip()
    if not raw:
        return None
    parsed = urlparse(raw)
    if parsed.scheme.lower() in {"http", "https", "mailto"}:
        return raw
    if not parsed.scheme and raw.startswith("/"):
        return raw
    if not parsed.scheme and not raw.startswith("//"):
        return raw
    return None


class _AllowlistParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l in {"script", "style"}:
            self._skip_depth += 1
            return
        if self._skip_depth or tag_l not in ALLOWED_TAGS:
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        kept: list[str] = []
        if tag_l == "a":
            href = _safe_href(attr_map.get("href", ""))
            if href is not None:
                kept.append(f'href="{escape_attr(href)}"')
        class_val = attr_map.get("class", "")
        if class_val:
            allowed = [c for c in class_val.split() if c in ALLOWED_CLASSES]
            if allowed:
                kept.append(f'class="{" ".join(allowed)}"')
        attr_s = (" " + " ".join(kept)) if kept else ""
        self._parts.append(f"<{tag_l}{attr_s}>")

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in {"script", "style"} and self._skip_depth:
            self._skip_depth -= 1
            return
        if self._skip_depth or tag_l not in ALLOWED_TAGS or tag_l in VOID_TAGS:
            return
        self._parts.append(f"</{tag_l}>")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        self._parts.append(escape_text(data))

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth:
            return
        self._parts.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        if self._skip_depth:
            return
        self._parts.append(f"&#{name};")

    def result(self) -> str:
        return "".join(self._parts)


def sanitize_section_html(html: str) -> str:
    """Strip disallowed tags, styles, and classes from model section HTML."""
    parser = _AllowlistParser()
    parser.feed(html or "")
    parser.close()
    return parser.result()
