from collections.abc import Callable

from app.features.deep_research.agent.scoping.state import (
    ResearchBriefDraft,
    ScopingState,
    validate_report_theme,
)

BriefFn = Callable[[list[dict]], ResearchBriefDraft]


def make_write_research_brief(brief_fn: BriefFn):
    """Build a node that drafts a Research Brief and validates Report Theme."""

    def write_research_brief(state: ScopingState) -> dict:
        draft = brief_fn(state["messages"])
        theme = validate_report_theme(draft.report_theme)
        brief_payload = draft.model_dump(mode="json")
        brief_payload["report_theme"] = theme
        return {
            "research_brief": brief_payload,
            "report_theme": theme,
            "scoping_outcome": None,
        }

    return write_research_brief


def present_verification(state: ScopingState) -> dict:
    """Present the verification summary and mark outcome as verification."""
    summary = (state.get("assistant_text") or "").strip() or (
        "Please verify the research brief before accepting."
    )
    return {
        "assistant_text": summary,
        "scoping_outcome": "verification",
        "messages": [{"role": "assistant", "content": summary}],
    }
