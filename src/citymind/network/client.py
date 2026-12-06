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

from citymind.network.access import require_provider_access

from citymind.network.config import (
    DEFAULT_RETRY_POLICY,
    RetryPolicy,
)
from citymind.network.errors import (
    NetworkRequestFailed,
    RetryExhausted,
    ResponseLimitExceeded,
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

MUNICIPAL_MAX_RESPONSE_BYTES = 256 * 1024
IZMIR_MAX_RESPONSE_BYTES = MUNICIPAL_MAX_RESPONSE_BYTES

BOUNDED_MUNICIPAL_PROVIDERS = frozenset({
    "izmir_municipality",
    "vienna_municipality",
    "catalonia_xvpca",
})


class SecureHTTPClient:
    """Bounded outbound GET requests."""

    def __init__(
        self,
        provider: str,
        *,
        timeout: float = 20.0,
        retry_policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    ):
        if provider not in (
            "openaq",
            "open_meteo",
            "izmir_municipality",
            "vienna_municipality",
            "catalonia_xvpca",
        ):
            raise URLPolicyViolation()

        if (
            type(timeout) not in (int, float)
            or not math.isfinite(timeout)
            or not 0 < timeout <= 60
        ):
            raise ValueError("Invalid HTTP timeout")

        if type(retry_policy) is not RetryPolicy:
            raise ValueError("Invalid retry policy")

        if provider in BOUNDED_MUNICIPAL_PROVIDERS:
            if retry_policy is DEFAULT_RETRY_POLICY:
                retry_policy = RetryPolicy(max_retries=0)

            if retry_policy.max_retries != 0:
                raise ValueError(
                    "Izmir provider requires zero retries"
                    if provider == "izmir_municipality"
                    else "Vienna provider requires zero retries"
                    if provider == "vienna_municipality"
                    else "Barcelona provider requires zero retries"
                )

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

    def _get_bounded_municipal_response(
        self,
        url: str,
        timeout: float,
    ) -> httpx.Response:

        require_provider_access(self._provider)

        if self._provider == "catalonia_xvpca":
            validate_outbound_url(self._provider, url)

        with self._client.stream(
            "GET",
            url,
            headers={"Accept-Encoding": "identity"},
            timeout=timeout,
            follow_redirects=False,
        ) as response:

            if not 200 <= response.status_code < 300:
                # Never consume or decode an untrusted error body.
                # Preserve only headers needed by retry handling.
                safe_headers = {}

                retry_after = response.headers.get(
                    "Retry-After"
                )

                if retry_after is not None:
                    safe_headers["Retry-After"] = retry_after

                return httpx.Response(
                    status_code=response.status_code,
                    headers=safe_headers,
                    request=response.request,
                    content=b"",
                )

            encoding = response.headers.get(
                "Content-Encoding", "identity"
            ).strip().lower()

            if encoding != "identity":
                raise NetworkRequestFailed()

            length = response.headers.get(
                "Content-Length"
            )

            if length is not None:
                if (
                    not length.isascii()
                    or not length.isdecimal()
                    or len(length) > 20
                ):
                    raise NetworkRequestFailed()

                if int(length) > IZMIR_MAX_RESPONSE_BYTES:
                    raise ResponseLimitExceeded()

            body = bytearray()
            budget = get_active_budget()

            for chunk in response.iter_raw(
                chunk_size=8192
            ):
                if budget is not None:
                    budget.ensure_active()

                if (
                    len(body) + len(chunk)
                    > IZMIR_MAX_RESPONSE_BYTES
                ):
                    raise ResponseLimitExceeded()

                body.extend(chunk)

            if (
                length is not None
                and len(body) != int(length)
            ):
                raise NetworkRequestFailed()

            return httpx.Response(
                status_code=response.status_code,
                headers=response.headers,
                content=bytes(body),
                request=response.request,
            )

    def _get_bounded_izmir_response(
        self,
        url: str,
        timeout: float,
    ) -> httpx.Response:
        """Compatibility wrapper for Izmir response handling."""

        if self._provider != "izmir_municipality":
            raise URLPolicyViolation()

        return self._get_bounded_municipal_response(
            url,
            timeout,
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

        require_provider_access(self._provider)

        validate_outbound_url(
            self._provider,
            url,
        )

        if self._provider in BOUNDED_MUNICIPAL_PROVIDERS:
            if params is not None or headers is not None:
                raise URLPolicyViolation()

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
                if self._provider in BOUNDED_MUNICIPAL_PROVIDERS:
                    response = self._get_bounded_municipal_response(
                        url,
                        timeout,
                    )
                else:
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
