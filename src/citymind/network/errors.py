"""Sanitized network security exceptions."""


class NetworkSecurityError(RuntimeError):
    code = "network_security_error"
    message = "Network operation rejected"

    def __init__(self):
        super().__init__(self.message)

    def to_dict(self):
        return {
            "code": self.code,
            "message": self.message,
        }


class URLPolicyViolation(NetworkSecurityError):
    code = "url_policy_violation"
    message = "Destination is not permitted"


class RetryExhausted(NetworkSecurityError):
    code = "retry_exhausted"
    message = "Network retry limit reached"


class RetryDelayExceeded(NetworkSecurityError):
    code = "retry_delay_exceeded"
    message = "Required retry delay exceeds permitted limits"


class NetworkRequestFailed(NetworkSecurityError):
    code = "network_request_failed"
    message = "External network request failed"


class ResponseLimitExceeded(NetworkSecurityError):
    code = "response_limit_exceeded"
    message = "External response exceeds permitted limits"
