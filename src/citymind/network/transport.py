"""Restricted HTTP transport for Groq SDK requests."""

import httpx

from citymind.audit.instrumentation import instrument_operation
from citymind.audit.schemas import AuditComponent

from citymind.network.errors import URLPolicyViolation
from citymind.network.rate_limiter import (
    acquire_request_slot,
)
from citymind.network.url_policy import (
    validate_outbound_url,
    resolve_public_addresses,
)
from citymind.runtime.context import get_active_budget


class SecureGroqTransport(httpx.HTTPTransport):
    """Enforce outbound network policy for Groq."""

    def __init__(self):
        super().__init__(
            verify=True,
            retries=0,
            trust_env=False,
        )

    @instrument_operation(
        AuditComponent.NETWORK,
        provider="groq",
        method="POST",
    )
    def handle_request(
        self,
        request: httpx.Request,
    ) -> httpx.Response:

        url = str(request.url)

        validate_outbound_url("groq", url)

        if (
            request.method != "POST"
            or request.url.path
            != "/openai/v1/chat/completions"
        ):
            raise URLPolicyViolation()

        if request.headers.get("host", "").lower() not in (
            "api.groq.com",
            "api.groq.com:443",
        ):
            raise URLPolicyViolation()

        budget = get_active_budget()

        if budget is not None:
            budget.ensure_active()

        acquire_request_slot("groq")

        resolve_public_addresses("groq", url)

        if budget is not None:
            budget.ensure_active()

            timeout = budget.effective_timeout(
                budget.limits.max_runtime_seconds
            )

            current = request.extensions.get(
                "timeout", {}
            )

            request.extensions["timeout"] = {
                name: min(
                    timeout,
                    current[name],
                )
                if current.get(name) is not None
                else timeout
                for name in (
                    "connect",
                    "read",
                    "write",
                    "pool",
                )
            }

        response = super().handle_request(request)

        try:
            if budget is not None:
                budget.ensure_active()

            if 300 <= response.status_code < 400:
                raise URLPolicyViolation()

        except BaseException:
            response.close()
            raise

        return response


def create_secure_groq_http_client(
    timeout: float,
) -> httpx.Client:
    """Create an HTTP client with restricted transport."""

    return httpx.Client(
        transport=SecureGroqTransport(),
        timeout=timeout,
        follow_redirects=False,
        trust_env=False,
    )
