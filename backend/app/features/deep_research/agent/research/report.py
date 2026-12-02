"""Final report generation + persist_outputs (assemble → MinIO → Document registry)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID

from langchain_core.messages import AIMessage

from app.features.deep_research.agent.research.state import ResearchFinding, ResearchState
from app.features.deep_research.document_keys import (
    DOCUMENT_KIND_FINAL,
    DOCUMENT_KIND_INTERMEDIATE,
    HTML_CONTENT_TYPE,
    run_object_key,
)
from app.features.deep_research.report_html import assemble_report_html
from app.features.deep_research.storage.object_store import ObjectStore


class DocumentRegistrar(Protocol):
    def register_document(
        self,
        *,
        project_id: UUID,
        run_id: UUID,
        kind: str,
        title: str,
        object_key: str,
        content_type: str,
        byte_size: int,
    ) -> Any: ...


def final_report_generation(state: ResearchState | dict[str, Any]) -> dict[str, Any]:
    """Synthesize section HTML from findings only — no web search."""
    findings: list[ResearchFinding] = list(state.get("findings") or [])
    title = (state.get("report_title") or "Research report").strip()
    sections = _sections_from_findings(findings)
    sources = _sources_html(findings)
    body = (
        f"<h2>Executive summary</h2>"
        f"<p>Synthesized from {len(findings)} research finding(s).</p>"
        f"{sections}"
    )
    return {
        "final_sections_html": body,
        "sources_html": sources,
        "report_title": title,
        "messages": [
            AIMessage(content=f"Here is the final report draft for: {title}")
        ],
    }


def persist_outputs(
    state: ResearchState | dict[str, Any],
    *,
    store: DocumentRegistrar,
    objects: ObjectStore,
    publish_intermediate: bool = False,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Assemble themed HTML, write to object store, register Documents."""
    user_id = UUID(str(state["user_id"]))
    project_id = UUID(str(state["project_id"]))
    run_id = UUID(str(state["run_id"]))
    theme = state.get("report_theme")
    generated = generated_at or datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    project_label = str(state.get("project_label") or project_id)
    run_label = str(state.get("run_label") or run_id)
    brief_label = str(state.get("brief_label") or "")

    if publish_intermediate:
        inter_sections = (
            state.get("intermediate_sections_html")
            or state.get("final_sections_html")
            or _sections_from_findings(list(state.get("findings") or []))
        )
        inter_title = str(
            state.get("intermediate_title") or "Intermediate research notes"
        )
        inter_html = assemble_report_html(
            title=inter_title,
            sections_html=str(inter_sections),
            report_theme=theme,
            project_label=project_label,
            run_label=run_label,
            brief_label=brief_label,
            generated_at=generated,
            sources_html=str(state.get("sources_html") or ""),
        )
        inter_key = run_object_key(
            user_id, project_id, run_id, "intermediate_report.html"
        )
        inter_bytes = inter_html.encode("utf-8")
        objects.put_bytes(inter_key, inter_bytes, content_type=HTML_CONTENT_TYPE)
        store.register_document(
            project_id=project_id,
            run_id=run_id,
            kind=DOCUMENT_KIND_INTERMEDIATE,
            title=inter_title,
            object_key=inter_key,
            content_type=HTML_CONTENT_TYPE,
            byte_size=len(inter_bytes),
        )

    sections = state.get("final_sections_html") or ""
    title = str(state.get("report_title") or "Research report")
    final_html = assemble_report_html(
        title=title,
        sections_html=str(sections),
        report_theme=theme,
        project_label=project_label,
        run_label=run_label,
        brief_label=brief_label,
        generated_at=generated,
        sources_html=str(state.get("sources_html") or ""),
    )
    final_key = run_object_key(user_id, project_id, run_id, "final_report.html")
    final_bytes = final_html.encode("utf-8")
    objects.put_bytes(final_key, final_bytes, content_type=HTML_CONTENT_TYPE)
    store.register_document(
        project_id=project_id,
        run_id=run_id,
        kind=DOCUMENT_KIND_FINAL,
        title=title,
        object_key=final_key,
        content_type=HTML_CONTENT_TYPE,
        byte_size=len(final_bytes),
    )
    return {
        # Pointer only — never park assembled HTML in graph/checkpointer state.
        "final_report": final_key,
    }


def _sections_from_findings(findings: list[ResearchFinding]) -> str:
    if not findings:
        return "<h2>Findings</h2><p>No structured findings were extracted.</p>"
    parts: list[str] = ["<h2>Findings</h2>"]
    for finding in findings:
        parts.append(f"<h3>{_escape(finding['topic'])}</h3>")
        parts.append(f"<p>{_escape(finding['summary'])}</p>")
    parts.append("<h2>Sources overview</h2>")
    parts.append("<p>See the sources section for cited URLs.</p>")
    parts.append("<h2>Limitations</h2>")
    parts.append(
        "<p>This report synthesizes collected findings only; "
        "no additional web research was performed in the final writer.</p>"
    )
    return "".join(parts)


def _sources_html(findings: list[ResearchFinding]) -> str:
    items: list[str] = []
    seen: set[str] = set()
    for finding in findings:
        for source in finding.get("sources") or []:
            url = source.get("url") or ""
            if not url or url in seen:
                continue
            seen.add(url)
            title = source.get("title") or url
            items.append(
                f'<li><a href="{_escape(url)}">{_escape(title)}</a></li>'
            )
    if not items:
        return ""
    return f'<ul class="source-list">{"".join(items)}</ul>'


def _escape(value: str) -> str:
    from html import escape

    return escape(value, quote=True)
