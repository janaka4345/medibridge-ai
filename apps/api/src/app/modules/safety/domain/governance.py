"""Pure governance rules for Clinical Ruleset lifecycle and fail-closed draft mode."""

from uuid import UUID

from app.modules.safety.domain.errors import (
    DraftModeNotAllowedError,
    InvalidRulesetTransitionError,
    SelfApprovalNotAllowedError,
)
from app.modules.safety.domain.models import RulesetStatus

ALLOWED_DRAFT_MODE_ENVS: frozenset[str] = frozenset({"local", "dev", "test"})

_ALLOWED_TRANSITIONS: dict[RulesetStatus, frozenset[RulesetStatus]] = {
    RulesetStatus.DRAFT: frozenset({RulesetStatus.IN_REVIEW}),
    RulesetStatus.IN_REVIEW: frozenset({RulesetStatus.APPROVED, RulesetStatus.DRAFT}),
    RulesetStatus.APPROVED: frozenset({RulesetStatus.ACTIVE, RulesetStatus.ARCHIVED}),
    RulesetStatus.ACTIVE: frozenset({RulesetStatus.ARCHIVED}),
    RulesetStatus.ARCHIVED: frozenset(),
}


def assert_dev_allow_draft_allowed(app_env: str, dev_allow_draft: bool) -> None:
    """Fail closed if dev_allow_draft is enabled outside local/dev/test."""
    if dev_allow_draft and app_env not in ALLOWED_DRAFT_MODE_ENVS:
        raise DraftModeNotAllowedError(
            f"dev_allow_draft is forbidden when APP_ENV={app_env!r}. "
            "Draft clinical rulesets may only run in {'local', 'dev', 'test'}."
        )


def assert_valid_ruleset_transition(
    current_status: RulesetStatus,
    target_status: RulesetStatus,
) -> None:
    """Enforce the Clinical Ruleset lifecycle state machine."""
    allowed = _ALLOWED_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise InvalidRulesetTransitionError(
            f"Cannot transition Clinical Ruleset from {current_status.value!r} "
            f"to {target_status.value!r}."
        )


def assert_distinct_clinical_reviewer(
    created_by: UUID | None,
    approved_by: UUID,
) -> None:
    """Prevent self-approval: approved_by must differ from created_by."""
    if created_by is not None and created_by == approved_by:
        raise SelfApprovalNotAllowedError(
            "A Clinical Reviewer cannot approve a Clinical Ruleset they created."
        )
