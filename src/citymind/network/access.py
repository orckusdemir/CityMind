"""Fail-closed provider access policy."""

from citymind.network.errors import URLPolicyViolation


APPROVED_NETWORK_PROVIDERS = frozenset({
    "izmir_municipality",
    "openaq",
    "open_meteo",
    "groq",
})


def require_provider_access(provider: str) -> None:
    """Reject providers without explicit network approval."""

    if (
        type(provider) is not str
        or provider not in APPROVED_NETWORK_PROVIDERS
    ):
        raise URLPolicyViolation()
