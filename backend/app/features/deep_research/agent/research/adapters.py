"""Adapter nodes: outer Research state ↔ deep agent message contract."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from langchain_core.messages import AIMessage, HumanMessage

from app.features.deep_research.agent.research.state import (
    ResearchFinding,
    ResearchSource,
    ResearchState,
)

_FINDING_RE = re.compile(
    r"###\s*Finding:\s*(?P<topic>.+?)\n"
    r"Summary:\s*(?P<summary>.+?)\n"
    r"Sources:\s*\n(?P<sources>(?:[-*].+\n?)+)",
    re.IGNORECASE | re.DOTALL,
)
_SOURCE_LINE_RE = re.compile(
    r"^[-*]\s*(?P<url>\S+)(?:\s*\((?P<title>[^)]+)\))?\s*$",
    re.MULTILINE,
)


def prepare_research_input(state: ResearchState | dict[str, Any]) -> dict[str, Any]:
    """Convert ``research_brief`` into a HumanMessage for the deep agent."""
    brief = (state.get("research_brief") or "").strip()
    content = (
        "Research this scoped brief. Use subagents for web research. "
        "Return structured findings and write a draft report artifact.\n\n"
        f"<research_brief>\n{brief}\n</research_brief>"
    )
    return {"messages": [HumanMessage(content=content)]}


def extract_research_output(state: ResearchState | dict[str, Any]) -> dict[str, Any]:
    """Parse deep-agent messages into findings; record errors for empty/malformed."""
    messages = state.get("messages") or []
    text = _latest_ai_text(messages)
    errors: list[str] = list(state.get("errors") or [])

    if not text.strip():
        errors.append("empty research output: no assistant content to extract")
        return {"findings": [], "errors": errors}

    findings = _parse_findings(text)
    if not findings:
        # May still have prose; treat as missing structured findings.
        errors.append("empty research output: no structured findings found")
        return {"findings": [], "errors": errors}

    citation_errors = _validate_citations(findings)
    errors.extend(citation_errors)
    return {"findings": findings, "errors": errors}


def _latest_ai_text(messages: list[Any]) -> str:
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            content = msg.content
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = []
                for block in content:
                    if isinstance(block, str):
                        parts.append(block)
                    elif isinstance(block, dict) and block.get("type") == "text":
                        parts.append(str(block.get("text", "")))
                return "".join(parts)
        if isinstance(msg, dict) and msg.get("role") == "assistant":
            return str(msg.get("content") or "")
    return ""


def _parse_findings(text: str) -> list[ResearchFinding]:
    findings: list[ResearchFinding] = []
    for match in _FINDING_RE.finditer(text):
        sources: list[ResearchSource] = []
        for src in _SOURCE_LINE_RE.finditer(match.group("sources")):
            url = src.group("url").strip()
            title = (src.group("title") or "").strip() or url
            sources.append({"url": url, "title": title})
        findings.append(
            {
                "topic": match.group("topic").strip(),
                "summary": match.group("summary").strip(),
                "sources": sources,
            }
        )
    return findings


def _validate_citations(findings: list[ResearchFinding]) -> list[str]:
    errors: list[str] = []
    for finding in findings:
        if not finding["sources"]:
            errors.append(
                f"malformed citations: finding '{finding['topic']}' has no sources"
            )
            continue
        for source in finding["sources"]:
            if not _looks_like_url(source["url"]):
                errors.append(
                    f"malformed citations: invalid source URL '{source['url']}' "
                    f"for finding '{finding['topic']}'"
                )
    return errors


def _looks_like_url(value: str) -> bool:
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
