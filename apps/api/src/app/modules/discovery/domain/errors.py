"""Pure domain errors for the discovery module."""

from __future__ import annotations


class DiscoveryDomainError(Exception):
    """Base error for the discovery module."""


class ModelProviderError(DiscoveryDomainError):
    """Raised when the LLM provider fails or returns an invalid payload."""

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class ModelProviderTimeoutError(ModelProviderError):
    """Raised when a model provider call exceeds its node timeout."""

    def __init__(self, message: str = "Model provider request timed out") -> None:
        super().__init__(message, retryable=True)


class ModelProviderRateLimitError(ModelProviderError):
    """Raised when the upstream model provider returns a rate-limit error."""

    def __init__(self, message: str = "Model provider rate limit exceeded") -> None:
        super().__init__(message, retryable=True)


class TurnBudgetExceededError(DiscoveryDomainError):
    """Raised when a turn exceeds its wall-clock or LLM-call budget."""


class RateLimitExceededError(DiscoveryDomainError):
    """Raised when a Guest Session or signed-in Patient exceeds discovery rate limits."""

    def __init__(
        self,
        message: str,
        *,
        limit_name: str,
        retry_after_seconds: int,
    ) -> None:
        super().__init__(message)
        self.limit_name = limit_name
        self.retry_after_seconds = retry_after_seconds
