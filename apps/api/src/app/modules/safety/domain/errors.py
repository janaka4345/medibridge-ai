"""Domain exceptions for the safety module."""


class SafetyDomainError(Exception):
    """Base exception for safety domain rule violations."""


class RulesetNotFoundError(SafetyDomainError):
    """Raised when a requested Clinical Ruleset does not exist."""


class DuplicateRulesetVersionError(SafetyDomainError):
    """Raised when attempting to create a Clinical Ruleset with an existing version."""


class InvalidRulesetTransitionError(SafetyDomainError):
    """Raised when a Clinical Ruleset lifecycle transition is invalid."""


class SelfApprovalNotAllowedError(SafetyDomainError):
    """Raised when the creator of a Clinical Ruleset attempts to approve it."""


class DraftModeNotAllowedError(SafetyDomainError):
    """Raised when dev_allow_draft is enabled outside local/dev/test environments."""


class RulesetValidationError(SafetyDomainError):
    """Raised when a Clinical Ruleset fails domain or referential validation."""
