"""Research state contracts for the Celery Research graph."""

from __future__ import annotations

from typing import NotRequired, TypedDict

from langgraph.graph import MessagesState


class ResearchSource(TypedDict):
    url: str
    title: str


class ResearchFinding(TypedDict):
    topic: str
    summary: str
    sources: list[ResearchSource]


class ResearchState(MessagesState):
    research_brief: NotRequired[str]
    findings: NotRequired[list[ResearchFinding]]
    final_report: NotRequired[str]
    final_sections_html: NotRequired[str]
    sources_html: NotRequired[str]
    report_theme: NotRequired[str]
    report_title: NotRequired[str]
    errors: NotRequired[list[str]]
    # Persist context (set by worker before invoke; not LLM-facing).
    user_id: NotRequired[str]
    project_id: NotRequired[str]
    run_id: NotRequired[str]
    project_label: NotRequired[str]
    run_label: NotRequired[str]
    brief_label: NotRequired[str]
