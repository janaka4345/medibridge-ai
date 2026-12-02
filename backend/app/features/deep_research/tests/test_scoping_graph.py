"""Scoping graph routing without live LLM."""

from app.features.deep_research.agent.scoping.graph import build_scoping_graph
from app.features.deep_research.agent.scoping.state import (
    ClarifyDecision,
    ResearchBriefDraft,
)


def test_clarify_routes_to_end_when_clarification_needed() -> None:
    def clarify_fn(_messages: list[dict]) -> ClarifyDecision:
        return ClarifyDecision(
            need_clarification=True,
            question="Which market and time window should we cover?",
        )

    def brief_fn(_messages: list[dict]) -> ResearchBriefDraft:
        raise AssertionError("brief_fn must not run when clarification is needed")

    graph = build_scoping_graph(clarify_fn, brief_fn=brief_fn)
    result = graph.invoke(
        {
            "messages": [
                {"role": "user", "content": "Research batteries"},
            ],
            "need_clarification": False,
            "assistant_text": "",
            "scoping_outcome": None,
            "research_brief": None,
            "report_theme": None,
        }
    )

    assert result["need_clarification"] is True
    assert result["scoping_outcome"] == "clarification"
    assert "market" in result["assistant_text"].lower()
    # Did not continue into brief/verification.
    assert result["messages"][-1]["content"] == result["assistant_text"]
    assert result.get("research_brief") in (None, {})


def test_brief_then_verify_end_writes_brief_and_validates_theme() -> None:
    def clarify_fn(_messages: list[dict]) -> ClarifyDecision:
        return ClarifyDecision(
            need_clarification=False,
            verification_summary=(
                "We will compare EV battery chemistries for EU passenger cars "
                "2020–2025 for product managers."
            ),
        )

    def brief_fn(_messages: list[dict]) -> ResearchBriefDraft:
        return ResearchBriefDraft(
            objective="Compare EV battery chemistries for EU passenger cars",
            research_questions=[
                "Which chemistries dominate EU passenger EVs 2020-2025?",
                "What tradeoffs matter for product managers?",
            ],
            in_scope=["EU passenger cars", "2020-2025"],
            out_of_scope=["Commercial vehicles", "pre-2020"],
            audience="Product managers",
            depth="Strategic overview",
            comparison_dimensions=["energy density", "cost", "safety"],
            date_sensitivity="Prefer sources from 2020 onward",
            output_shape="Comparative memo with sources",
            assumptions=["EU market data is representative"],
            report_theme="technical",
        )

    graph = build_scoping_graph(clarify_fn, brief_fn=brief_fn)
    result = graph.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Compare EV battery chemistries for EU passenger cars "
                        "2020-2025 for product managers."
                    ),
                },
            ],
            "need_clarification": False,
            "assistant_text": "",
            "scoping_outcome": None,
            "research_brief": None,
            "report_theme": None,
        }
    )

    assert result["need_clarification"] is False
    assert result["scoping_outcome"] == "verification"
    assert "product managers" in result["assistant_text"].lower()
    assert result["report_theme"] == "technical"
    brief = result["research_brief"]
    assert brief is not None
    assert brief["objective"].startswith("Compare EV battery")
    assert "Which chemistries dominate" in brief["research_questions"][0]


def test_unknown_or_missing_report_theme_falls_back_to_neutral() -> None:
    def clarify_fn(_messages: list[dict]) -> ClarifyDecision:
        return ClarifyDecision(
            need_clarification=False,
            verification_summary="Ready to verify the brief.",
        )

    def brief_fn(_messages: list[dict]) -> ResearchBriefDraft:
        return ResearchBriefDraft(
            objective="Map open-source LLM evaluation benchmarks",
            research_questions=["Which public benchmarks are widely cited?"],
            in_scope=["Open evaluation suites"],
            out_of_scope=["Proprietary vendor scorecards"],
            report_theme="neon-cyberpunk",
        )

    graph = build_scoping_graph(clarify_fn, brief_fn=brief_fn)
    result = graph.invoke(
        {
            "messages": [
                {"role": "user", "content": "Survey open LLM eval benchmarks"},
            ],
            "need_clarification": False,
            "assistant_text": "",
            "scoping_outcome": None,
            "research_brief": None,
            "report_theme": None,
        }
    )

    assert result["scoping_outcome"] == "verification"
    assert result["report_theme"] == "neutral"

    def brief_fn_missing(_messages: list[dict]) -> ResearchBriefDraft:
        return ResearchBriefDraft(
            objective="Map open-source LLM evaluation benchmarks",
            research_questions=["Which public benchmarks are widely cited?"],
            in_scope=["Open evaluation suites"],
            out_of_scope=["Proprietary vendor scorecards"],
            report_theme=None,
        )

    graph_missing = build_scoping_graph(clarify_fn, brief_fn=brief_fn_missing)
    missing = graph_missing.invoke(
        {
            "messages": [
                {"role": "user", "content": "Survey open LLM eval benchmarks"},
            ],
            "need_clarification": False,
            "assistant_text": "",
            "scoping_outcome": None,
            "research_brief": None,
            "report_theme": None,
        }
    )
    assert missing["report_theme"] == "neutral"