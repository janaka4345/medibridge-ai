from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.features.deep_research.agent.scoping.brief import BriefFn
from app.features.deep_research.agent.scoping.clarify import ClarifyFn
from app.features.deep_research.agent.scoping.graph import build_scoping_graph
from app.features.deep_research.agent.scoping.state import (
    ClarifyDecision,
    ResearchBriefDraft,
)
from app.shared.config import get_settings

CLARIFY_SYSTEM_PROMPT = """You are scoping a deep research request.
Decide whether you need one concise clarification from the user before writing a research brief.

Ask only when the request is genuinely ambiguous, such as:
- Unknown acronym or entity
- Scope too broad for one useful report
- Multiple intents that would produce different research plans
- Missing audience, geography, time range, comparison target, or decision criteria

If clarification is needed, set need_clarification=true and provide one short question.
If there is enough detail, set need_clarification=false and provide a brief verification_summary.
"""

BRIEF_SYSTEM_PROMPT = """You convert a clarify/verify conversation into a Research Brief.
Produce a scoped handoff contract the research engine can execute.

Include:
- objective
- research_questions
- in_scope and out_of_scope boundaries
- audience and depth when known
- comparison_dimensions when relevant
- date_sensitivity / freshness needs
- desired output_shape
- known assumptions
- report_theme: one of neutral, policy, clinical, technical, financial, environmental, cultural

Choose the Report Theme that best fits the subject matter. Prefer neutral when unsure.
"""


def _format_conversation(messages: list[dict]) -> str:
    lines: list[str] = []
    for message in messages:
        role = message.get("role", "user")
        content = message.get("content", "")
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def _chat_model() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(
        model=settings.openai_model,
        api_key=SecretStr(settings.openai_api_key),
        temperature=0,
    )


def make_llm_clarify_fn() -> ClarifyFn:
    structured = _chat_model().with_structured_output(ClarifyDecision)

    def clarify_fn(messages: list[dict]) -> ClarifyDecision:
        conversation = _format_conversation(messages)
        result = structured.invoke(
            [
                {"role": "system", "content": CLARIFY_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Conversation so far:\n"
                        f"{conversation}\n\n"
                        "Decide whether clarification is needed."
                    ),
                },
            ]
        )
        if isinstance(result, ClarifyDecision):
            return result
        return ClarifyDecision.model_validate(result)

    return clarify_fn


def make_llm_brief_fn() -> BriefFn:
    structured = _chat_model().with_structured_output(ResearchBriefDraft)

    def brief_fn(messages: list[dict]) -> ResearchBriefDraft:
        conversation = _format_conversation(messages)
        result = structured.invoke(
            [
                {"role": "system", "content": BRIEF_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Conversation so far:\n"
                        f"{conversation}\n\n"
                        "Write the Research Brief."
                    ),
                },
            ]
        )
        if isinstance(result, ResearchBriefDraft):
            return result
        return ResearchBriefDraft.model_validate(result)

    return brief_fn


_clarify_fn_override: ClarifyFn | None = None
_brief_fn_override: BriefFn | None = None


def set_clarify_fn(clarify_fn: ClarifyFn | None) -> None:
    global _clarify_fn_override
    _clarify_fn_override = clarify_fn


def set_brief_fn(brief_fn: BriefFn | None) -> None:
    global _brief_fn_override
    _brief_fn_override = brief_fn


def get_clarify_fn() -> ClarifyFn:
    if _clarify_fn_override is not None:
        return _clarify_fn_override
    return make_llm_clarify_fn()


def get_brief_fn() -> BriefFn:
    if _brief_fn_override is not None:
        return _brief_fn_override
    return make_llm_brief_fn()


def run_scoping_turn(messages: list[dict]) -> dict:
    """Run one Scoping turn; returns final state (assistant_text + scoping_outcome)."""
    graph = build_scoping_graph(get_clarify_fn(), brief_fn=get_brief_fn())
    return graph.invoke(
        {
            "messages": messages,
            "need_clarification": False,
            "assistant_text": "",
            "scoping_outcome": None,
            "research_brief": None,
            "report_theme": None,
        }
    )
