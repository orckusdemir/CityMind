"""
CITYMIND LLM exception hierarchy.
"""


class LLMError(Exception):
    """Base exception for LLM operations."""


class LLMConfigurationError(LLMError):
    """Invalid or missing LLM configuration."""


class LLMConnectionError(LLMError):
    """Unable to communicate with the LLM provider."""


class LLMResponseError(LLMError):
    """Invalid or unusable LLM response."""


class LLMTimeoutError(LLMError):
    """LLM operation exceeded its time limit."""


class LLMRateLimitError(LLMConnectionError):
    """LLM provider rate limit or quota exceeded."""


class LLMUnsafeOutputError(LLMResponseError):
    """LLM output rejected by deterministic security guards."""


class ToolSelectionRejected(LLMResponseError):
    """The selected tool is outside the authorized catalog."""
