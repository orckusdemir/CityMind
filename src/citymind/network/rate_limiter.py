"""Thread-safe sliding window API rate limiter."""

import time
from collections import deque
from threading import Lock

from citymind.network.config import (
    PROVIDER_POLICIES,
    RateLimitPolicy,
    get_provider_policy,
)
from citymind.runtime.context import get_active_budget


class RateLimitExceeded(RuntimeError):
    """Raised when a request cannot obtain a rate limit slot."""


class SlidingWindowRateLimiter:

    def __init__(self, policy: RateLimitPolicy):
        self._policy = policy
        self._window_seconds = 60.0
        self._requests = deque()
        self._lock = Lock()

    def _prune(self, now: float) -> None:
        cutoff = now - self._window_seconds

        while (
            self._requests
            and self._requests[0] <= cutoff
        ):
            self._requests.popleft()

    def acquire(self) -> None:
        """Acquire permission to make one API request."""

        budget = get_active_budget()

        deadline = (
            time.monotonic()
            + self._policy.max_wait_seconds
        )

        while True:

            if budget is not None:
                budget.ensure_active()

            with self._lock:

                now = time.monotonic()

                self._prune(now)

                if now >= deadline:
                    raise RateLimitExceeded(
                        "API rate limit wait exceeded"
                    )

                if budget is not None:
                    budget.ensure_active()

                if (
                    len(self._requests)
                    < self._policy.requests_per_minute
                ):
                    self._requests.append(now)
                    return

                wait_seconds = (
                    self._requests[0]
                    + self._window_seconds
                    - now
                )

            remaining = deadline - time.monotonic()

            if budget is not None:
                remaining = min(
                    remaining,
                    budget.remaining_seconds(),
                )

            if remaining <= 0 or wait_seconds > remaining:
                if budget is not None:
                    budget.ensure_active()

                raise RateLimitExceeded(
                    "API rate limit wait exceeded"
                )

            time.sleep(
                min(wait_seconds, remaining, 0.25)
            )

    def snapshot(self) -> dict:
        """Return safe rate limiter metrics."""

        with self._lock:

            self._prune(time.monotonic())

            used = len(self._requests)

            return {
                "requests_per_minute":
                    self._policy.requests_per_minute,
                "used_requests": used,
                "remaining_requests":
                    self._policy.requests_per_minute - used,
                "window_seconds": self._window_seconds,
            }


_LIMITERS = {
    provider: SlidingWindowRateLimiter(policy)
    for provider, policy in PROVIDER_POLICIES.items()
}


def acquire_request_slot(provider: str) -> None:
    """Apply the shared provider-specific rate limiter."""

    get_provider_policy(provider)

    _LIMITERS[provider].acquire()


def get_rate_limit_snapshot(provider: str) -> dict:
    get_provider_policy(provider)

    return _LIMITERS[provider].snapshot()
