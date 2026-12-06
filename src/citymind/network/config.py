"""Central network rate limit configuration."""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class RateLimitPolicy:
    requests_per_minute: int
    max_wait_seconds: float = 10.0

    def __post_init__(self):
        if (
            type(self.requests_per_minute) is not int
            or not 1 <= self.requests_per_minute <= 600
        ):
            raise ValueError("Invalid request rate limit")

        if (
            type(self.max_wait_seconds) not in (int, float)
            or not 0 < self.max_wait_seconds <= 60
        ):
            raise ValueError("Invalid rate limit wait time")


PROVIDER_POLICIES = MappingProxyType({
    "catalonia_xvpca": RateLimitPolicy(
        requests_per_minute=1,
        max_wait_seconds=1.0,
    ),
    "vienna_municipality": RateLimitPolicy(
        requests_per_minute=1,
        max_wait_seconds=1.0,
    ),
    "izmir_municipality": RateLimitPolicy(
        requests_per_minute=1,
        max_wait_seconds=1.0,
    ),
    "openaq": RateLimitPolicy(
        requests_per_minute=10,
    ),
    "open_meteo": RateLimitPolicy(
        requests_per_minute=15,
    ),
    "groq": RateLimitPolicy(
        requests_per_minute=5,
    ),
})


def get_provider_policy(provider: str) -> RateLimitPolicy:
    if (
        type(provider) is not str
        or provider not in PROVIDER_POLICIES
    ):
        raise ValueError("Unsupported network provider")

    return PROVIDER_POLICIES[provider]


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_retries: int = 2
    base_delay_seconds: float = 1.0
    max_delay_seconds: float = 10.0
    jitter_ratio: float = 0.25

    def __post_init__(self):
        if (
            type(self.max_retries) is not int
            or not 0 <= self.max_retries <= 5
        ):
            raise ValueError("Invalid retry limit")

        if (
            type(self.base_delay_seconds)
            not in (int, float)
            or not 0 < self.base_delay_seconds <= 10
        ):
            raise ValueError("Invalid base retry delay")

        if (
            type(self.max_delay_seconds)
            not in (int, float)
            or not self.base_delay_seconds
            <= self.max_delay_seconds <= 60
        ):
            raise ValueError("Invalid maximum retry delay")

        if (
            type(self.jitter_ratio) not in (int, float)
            or not 0 <= self.jitter_ratio <= 1
        ):
            raise ValueError("Invalid jitter ratio")


DEFAULT_RETRY_POLICY = RetryPolicy()

RETRYABLE_STATUS_CODES = frozenset({
    429,
    500,
    502,
    503,
    504,
})
