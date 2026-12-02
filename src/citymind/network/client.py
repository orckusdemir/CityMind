"""Central secure HTTP client for environmental data APIs."""

import math

import httpx

from citymind.audit.instrumentation import instrument_operation
from citymind.audit.context import resolve_operation_correlation_id
from citymind.audit.integration import record_audit_event
from citymind.audit.schemas import (
    AuditComponent,
    AuditEventType,
    AuditOutcome,
)

from citymind.network.config import (
    DEFAULT_RETRY_POLICY,
    RetryPolicy,
)
from citymind.network.errors import (
    NetworkRequestFailed,
    RetryExhausted,
    URLPolicyViolation,
)
from citymind.network.rate_limiter import (
    acquire_request_slot,
)
from citymind.network.retry import (
    is_retryable_status,
    wait_before_retry,
)
from citymind.network.url_policy import (
    validate_outbound_url,
    resolve_public_addresses,
)
from citymind.runtime.context import get_active_budget

class SecureHTTPClient:
    """Bounded outbound GET requests."""

    def __init__(
        self,
        provider: str,
        *,
        timeout: float = 20.0,
        retry_policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    ):
        if provider not in ("openaq", "open_meteo"):
            raise URLPolicyViolation()

        if (
            type(timeout) not in (int, float)
            or not math.isfinite(timeout)
            or not 0 < timeout <= 60
        ):
            raise ValueError("Invalid HTTP timeout")

        if type(retry_policy) is not RetryPolicy:
            raise ValueError("Invalid retry policy")

        self._provider = provider
        self._timeout = timeout
        self._retry_policy = retry_policy

        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            trust_env=False,
            verify=True,
            transport=httpx.HTTPTransport(
                retries=0,
                trust_env=False,
            ),
        )

    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        self.close()

    def close(self):
        self._client.close()

    @instrument_operation(
        AuditComponent.NETWORK,
        method="GET",
    )
    def get(
        self,
        url: str,
        *,
        params=None,
        headers=None,
    ) -> httpx.Response:
        """Execute a bounded, allowlisted GET request."""

        validate_outbound_url(
            self._provider,
            url,
        )

        if headers is not None:
            if any(
                str(name).lower() in {
                    "host",
                    "proxy-authorization",
                    "connection",
                    "transfer-encoding",
                }
                for name in headers
            ):
                raise URLPolicyViolation()

        budget = get_active_budget()

        for attempt in range(
            self._retry_policy.max_retries + 1
        ):
            if budget is not None:
                budget.ensure_active()

            acquire_request_slot(self._provider)

            resolve_public_addresses(
                self._provider,
                url,
            )

            timeout = self._timeout

            if budget is not None:
                budget.ensure_active()
                budget.consume_tool_call()

                timeout = budget.effective_timeout(
                    min(
                        timeout,
                        budget.limits.tool_timeout_seconds,
                    )
                )

            retry_after = None

            try:
                response = self._client.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=timeout,
                    follow_redirects=False,
                )

            except (
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
            ):
                if budget is not None:
                    budget.ensure_active()

            except httpx.HTTPError:
                raise NetworkRequestFailed() from None

            else:
                if budget is not None:
                    budget.ensure_active()

                if 200 <= response.status_code < 300:
                    return response

                if not is_retryable_status(
                    response.status_code
                ):
                    response.close()
                    raise NetworkRequestFailed()

                retry_after = response.headers.get(
                    "Retry-After"
                )

                response.close()

            if attempt >= self._retry_policy.max_retries:
                raise RetryExhausted()

            record_audit_event(
                AuditEventType.NETWORK_RETRY,
                AuditComponent.NETWORK,
                AuditOutcome.RETRY,
                correlation_id=resolve_operation_correlation_id(),
                metadata={
                    "provider": self._provider,
                    "method": "GET",
                    "attempt": attempt + 1,
                },
            )

            wait_before_retry(
                attempt + 1,
                retry_after=retry_after,
                policy=self._retry_policy,
            )

        raise RetryExhausted()
