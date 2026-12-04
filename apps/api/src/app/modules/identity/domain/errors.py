class IdentityDomainError(Exception):
    """Base error for domain invariants in the identity module."""


class AuthenticationFailedError(IdentityDomainError):
    """Raised when credentials or session tokens are missing or invalid."""


class InactiveAccountError(IdentityDomainError):
    """Raised when a deactivated user attempts to authenticate or act."""


class RoleAuthorizationError(IdentityDomainError):
    """Raised when a user lacks any of the required RBAC roles."""


class RoleSeparationViolationError(IdentityDomainError):
    """Raised when a role assignment violates separation-of-duties invariants."""


class ContentIsolationViolationError(IdentityDomainError):
    """Raised when a Platform Operator attempts to access clinical or patient content."""


class SelfApprovalViolationError(IdentityDomainError):
    """Raised when an approval violates approved_by != created_by."""


class ConsentRequiredError(IdentityDomainError):
    """Raised when the active Consent Record version has not been accepted."""


class InvalidWebhookSignatureError(IdentityDomainError):
    """Raised when a Svix webhook signature is missing, expired, or invalid."""
