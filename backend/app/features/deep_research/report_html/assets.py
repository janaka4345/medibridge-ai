"""Load report_html static assets and build inlined CSS."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

_ASSET_ROOT = Path(__file__).resolve().parent
_FONT_DIR = _ASSET_ROOT / "fonts"
_PACK_DIR = _ASSET_ROOT / "packs"

_FONT_PLACEHOLDERS = {
    "__FONT_SOURCE_SERIF_4_400__": "source-serif-4-latin-400-normal.woff2",
    "__FONT_SOURCE_SERIF_4_600__": "source-serif-4-latin-600-normal.woff2",
    "__FONT_SOURCE_SANS_3_400__": "source-sans-3-latin-400-normal.woff2",
    "__FONT_SOURCE_SANS_3_600__": "source-sans-3-latin-600-normal.woff2",
    "__FONT_IBM_PLEX_MONO_400__": "ibm-plex-mono-latin-400-normal.woff2",
}


@lru_cache(maxsize=1)
def load_shell_template() -> str:
    return (_ASSET_ROOT / "shell.html").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _load_base_css() -> str:
    return (_ASSET_ROOT / "base.css").read_text(encoding="utf-8")


@lru_cache(maxsize=16)
def _load_pack_css(report_theme: str) -> str:
    path = _PACK_DIR / f"{report_theme}.css"
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=8)
def _font_data_uri(filename: str) -> str:
    raw = (_FONT_DIR / filename).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"data:font/woff2;base64,{b64}"


@lru_cache(maxsize=1)
def _css_with_embedded_fonts() -> str:
    css = _load_base_css()
    for placeholder, filename in _FONT_PLACEHOLDERS.items():
        css = css.replace(placeholder, _font_data_uri(filename))
    return css


def build_embedded_styles(report_theme: str) -> str:
    """Return pack + base CSS with fonts inlined as data URIs."""
    return f"{_load_pack_css(report_theme)}\n{_css_with_embedded_fonts()}"
