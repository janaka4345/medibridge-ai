"""Adapter seam: prepare_research_input / extract_research_output contracts."""

from langchain_core.messages import AIMessage, HumanMessage

from app.features.deep_research.agent.research.adapters import (
    extract_research_output,
    prepare_research_input,
)


def test_prepare_research_input_wraps_brief_in_human_message() -> None:
    brief = (
        "Compare EV battery chemistries for EU passenger cars 2020–2025 "
        "for product managers."
    )
    result = prepare_research_input(
        {
            "research_brief": brief,
            "messages": [],
            "findings": [],
            "errors": [],
        }
    )

    assert "messages" in result
    assert len(result["messages"]) == 1
    msg = result["messages"][0]
    assert isinstance(msg, HumanMessage)
    assert "<research_brief>" in msg.content
    assert brief in msg.content
    assert "subagents" in msg.content.lower() or "research" in msg.content.lower()


def test_extract_research_output_parses_structured_findings() -> None:
    result = extract_research_output(
        {
            "research_brief": "Battery chemistries",
            "messages": [
                AIMessage(
                    content=(
                        "## Findings\n"
                        "### Finding: LFP adoption\n"
                        "Summary: LFP share grew in EU passenger EVs.\n"
                        "Sources:\n"
                        "- https://example.com/lfp (Example Energy)\n"
                    )
                )
            ],
            "findings": [],
            "errors": [],
        }
    )

    assert len(result["findings"]) >= 1
    finding = result["findings"][0]
    assert finding["topic"]
    assert finding["summary"]
    assert isinstance(finding["sources"], list)
    assert finding["sources"][0]["url"] == "https://example.com/lfp"
    assert result.get("errors", []) == []


def test_extract_research_output_empty_output_records_error() -> None:
    result = extract_research_output(
        {
            "research_brief": "Battery chemistries",
            "messages": [AIMessage(content="")],
            "findings": [],
            "errors": [],
        }
    )

    assert result["findings"] == []
    assert any("empty" in e.lower() for e in result["errors"])


def test_extract_research_output_malformed_citations_record_error() -> None:
    result = extract_research_output(
        {
            "research_brief": "Battery chemistries",
            "messages": [
                AIMessage(
                    content=(
                        "## Findings\n"
                        "### Finding: Something\n"
                        "Summary: A claim without usable sources.\n"
                        "Sources:\n"
                        "- not-a-url\n"
                    )
                )
            ],
            "findings": [],
            "errors": [],
        }
    )

    assert any("source" in e.lower() or "citation" in e.lower() for e in result["errors"])
