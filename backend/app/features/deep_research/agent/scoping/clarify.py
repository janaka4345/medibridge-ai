from collections.abc import Callable

from app.features.deep_research.agent.scoping.state import ClarifyDecision, ScopingState

ClarifyFn = Callable[[list[dict]], ClarifyDecision]


def make_clarify_with_user(clarify_fn: ClarifyFn):
    """Build a clarify node that uses injected structured-output decision logic."""

    def clarify_with_user(state: ScopingState) -> dict:
        decision = clarify_fn(state["messages"])
        if decision.need_clarification:
            question = (decision.question or "").strip() or (
                "Could you share more detail about the research scope?"
            )
            return {
                "need_clarification": True,
                "assistant_text": question,
                "scoping_outcome": "clarification",
                "messages": [{"role": "assistant", "content": question}],
            }

        summary = (decision.verification_summary or "").strip() or (
            "Ready to draft a research brief from the conversation so far."
        )
        # Defer assistant Message append to present_verification (Postgres is SoT).
        return {
            "need_clarification": False,
            "assistant_text": summary,
            "scoping_outcome": None,
        }

    return clarify_with_user


def route_after_clarify(state: ScopingState) -> str:
    if state.get("need_clarification"):
        return "__end__"
    return "write_research_brief"
