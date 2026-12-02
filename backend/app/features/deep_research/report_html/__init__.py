"""Research HTML report assembly: theme packs, sanitize, self-contained shell."""

from __future__ import annotations

from html import escape as html_escape

from app.features.deep_research.agent.scoping.state import validate_report_theme
from app.features.deep_research.report_html.assets import (
    build_embedded_styles,
    load_shell_template,
)
from app.features.deep_research.report_html.headings import (
    build_toc_html,
    inject_heading_ids,
)
from app.features.deep_research.report_html.sanitize import sanitize_section_html

__all__ = ["assemble_report_html"]


def assemble_report_html(
    *,
    title: str,
    sections_html: str,
    report_theme: str | None,
    project_label: str,
    run_label: str,
    brief_label: str,
    generated_at: str,
    sources_html: str = "",
) -> str:
    """Assemble a self-contained research-article HTML document.

    Model-facing input is semantic section HTML only. Theme unknown/missing →
    ``neutral``.
    """
    resolved = validate_report_theme(report_theme)
    safe_title = html_escape(title)
    clean_sections = sanitize_section_html(sections_html)
    sections_with_ids, headings = inject_heading_ids(clean_sections)
    toc = build_toc_html(headings)
    clean_sources = sanitize_section_html(sources_html) if sources_html else ""
    sources_block = (
        f'<section class="sources">{clean_sources}</section>' if clean_sources else ""
    )
    styles = build_embedded_styles(resolved)
    return (
        load_shell_template()
        .replace("{{report_theme}}", html_escape(resolved))
        .replace("{{title}}", safe_title)
        .replace("{{styles}}", styles)
        .replace("{{project_label}}", html_escape(project_label))
        .replace("{{run_label}}", html_escape(run_label))
        .replace("{{brief_label}}", html_escape(brief_label))
        .replace("{{generated_at}}", html_escape(generated_at))
        .replace("{{toc}}", toc)
        .replace("{{sections}}", sections_with_ids)
        .replace("{{sources}}", sources_block)
    )
