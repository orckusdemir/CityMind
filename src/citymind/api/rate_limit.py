"""Bounded process-local API rate limiter."""

from collections import deque
from threading import Lock
from time import monotonic


class RateLimiter:

    def __init__(
        self,
        window_seconds: int = 60,
        max_clients: int = 2048,
    ):
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self._requests = {}
        self._lock = Lock()

    def allow(
        self,
        client_id: str,
        bucket: str,
        limit: int,
    ) -> bool:

        now = monotonic()
        cutoff = now - self.window_seconds
        key = (client_id, bucket)

        with self._lock:

            if key not in self._requests:

                expired = [
                    item
                    for item, timestamps
                    in self._requests.items()
                    if not timestamps
                    or timestamps[-1] <= cutoff
                ]

                for item in expired:
                    del self._requests[item]

                if len(self._requests) >= self.max_clients:
                    return False

                self._requests[key] = deque()

            timestamps = self._requests[key]

            while timestamps and timestamps[0] <= cutoff:
                timestamps.popleft()

            if len(timestamps) >= limit:
                return False

            timestamps.append(now)

            return True


api_rate_limiter = RateLimiter()
