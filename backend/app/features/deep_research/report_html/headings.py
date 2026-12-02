"""Inject stable heading ids and build an optional TOC."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from app.features.deep_research.report_html.escape import escape_attr, escape_text

_HEADING_TAGS = frozenset({"h2", "h3", "h4"})
_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def slugify(text: str) -> str:
    slug = _NON_ALNUM.sub("-", text.strip().lower()).strip("-")
    return slug or "section"


class _HeadingPass(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._heading_depth = 0
        self._heading_tag: str | None = None
        self._heading_attrs: list[tuple[str, str | None]] = []
        self._heading_inner: list[str] = []
        self._heading_plain: list[str] = []
        self.headings: list[tuple[str, str, str]] = []  # tag, id, plain text
        self._used_ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if self._heading_depth == 0 and tag_l in _HEADING_TAGS:
            self._heading_depth = 1
            self._heading_tag = tag_l
            self._heading_attrs = list(attrs)
            self._heading_inner = []
            self._heading_plain = []
            return
        if self._heading_depth:
            self._heading_depth += 1
            self._heading_inner.append(self._serialize_start(tag_l, attrs))
            return
        self._parts.append(self._serialize_start(tag_l, attrs))

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if self._heading_depth:
            if self._heading_depth == 1 and tag_l == self._heading_tag:
                plain = "".join(self._heading_plain)
                heading_id = self._unique_id(slugify(plain))
                attrs = [(k, v) for k, v in self._heading_attrs if k.lower() != "id"]
                attrs.append(("id", heading_id))
                assert self._heading_tag is not None
                self._parts.append(self._serialize_start(self._heading_tag, attrs))
                self._parts.append("".join(self._heading_inner))
                self._parts.append(f"</{self._heading_tag}>")
                self.headings.append((self._heading_tag, heading_id, plain))
                self._heading_depth = 0
                self._heading_tag = None
                return
            self._heading_depth -= 1
            self._heading_inner.append(f"</{tag_l}>")
            return
        self._parts.append(f"</{tag_l}>")

    def handle_data(self, data: str) -> None:
        escaped = escape_text(data)
        if self._heading_depth:
            self._heading_inner.append(escaped)
            self._heading_plain.append(data)
            return
        self._parts.append(escaped)

    def handle_entityref(self, name: str) -> None:
        token = f"&{name};"
        if self._heading_depth:
            self._heading_inner.append(token)
            self._heading_plain.append(token)
        else:
            self._parts.append(token)

    def handle_charref(self, name: str) -> None:
        token = f"&#{name};"
        if self._heading_depth:
            self._heading_inner.append(token)
            self._heading_plain.append(token)
        else:
            self._parts.append(token)

    def _unique_id(self, base: str) -> str:
        candidate = base
        n = 2
        while candidate in self._used_ids:
            candidate = f"{base}-{n}"
            n += 1
        self._used_ids.add(candidate)
        return candidate

    @staticmethod
    def _serialize_start(tag: str, attrs: list[tuple[str, str | None]]) -> str:
        if tag == "hr":
            return "<hr>"
        parts = [f"<{tag}"]
        for key, value in attrs:
            if value is None:
                parts.append(f" {key}")
            else:
                parts.append(f' {key}="{escape_attr(value)}"')
        parts.append(">")
        return "".join(parts)

    def result(self) -> str:
        return "".join(self._parts)


def inject_heading_ids(html: str) -> tuple[str, list[tuple[str, str, str]]]:
    """Return HTML with heading ids and a list of (tag, id, plain text)."""
    parser = _HeadingPass()
    parser.feed(html or "")
    parser.close()
    return parser.result(), parser.headings


def build_toc_html(headings: list[tuple[str, str, str]]) -> str:
    """Build TOC nav markup; empty string when fewer than 3 headings."""
    if len(headings) < 3:
        return ""
    items = "".join(
        f'<li class="toc-{tag}"><a href="#{escape_attr(hid)}">{escape_text(text)}</a></li>'
        for tag, hid, text in headings
    )
    return f'<nav class="toc" aria-label="Table of contents"><ol>{items}</ol></nav>'
