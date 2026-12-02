from typing import Literal

from pydantic import BaseModel, Field
from typing_extensions import Annotated, TypedDict
import operator

REPORT_THEMES = frozenset(
    {
        "neutral",
        "policy",
        "clinical",
        "technical",
        "financial",
        "environmental",
        "cultural",
    }
)
DEFAULT_REPORT_THEME = "neutral"


class ClarifyDecision(BaseModel):
    need_clarification: bool
    question: str | None = Field(
        default=None,
        description="Concise clarification question when need_clarification is true",
    )
    verification_summary: str | None = Field(
        default=None,
        description="Short summary when enough detail exists to write a brief",
    )


class ResearchBriefDraft(BaseModel):
    """Structured handoff produced by write_research_brief (pre-persist)."""

    objective: str
    research_questions: list[str] = Field(default_factory=list)
    in_scope: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    audience: str | None = None
    depth: str | None = None
    comparison_dimensions: list[str] = Field(default_factory=list)
    date_sensitivity: str | None = None
    output_shape: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    report_theme: str | None = Field(
        default=None,
        description="Proposed Report Theme pack; server validates to closed enum",
    )


def validate_report_theme(proposed: str | None) -> str:
    """Unknown or missing theme → neutral."""
    if proposed is None:
        return DEFAULT_REPORT_THEME
    theme = proposed.strip().lower()
    if theme in REPORT_THEMES:
        return theme
    return DEFAULT_REPORT_THEME


class ScopingState(TypedDict):
    messages: Annotated[list[dict], operator.add]
    need_clarification: bool
    assistant_text: str
    scoping_outcome: Literal["clarification", "verification"] | None
    research_brief: dict | None
    report_theme: str | None
