"""Bounded sensitive-data redaction for audit metadata."""

import math
import re


REDACTED = "[REDACTED]"
TRUNCATED = "[TRUNCATED]"
UNSUPPORTED = "[UNSUPPORTED]"
CIRCULAR = "[CIRCULAR]"

MAX_DEPTH = 6
MAX_ITEMS = 50
MAX_STRING_LENGTH = 2048
MAX_KEY_LENGTH = 128
MAX_TOTAL_NODES = 256


SENSITIVE_KEY_MARKERS = frozenset({
    "apikey",
    "authorization",
    "password",
    "passwd",
    "credential",
    "secret",
    "token",
    "cookie",
    "privatekey",
    "databaseurl",
    "connectionstring",
    "clientsecret",
    "accesskey",
    "sessionid",
    "prompt",
    "completion",
    "responsebody",
    "requestbody",
    "payload",
    "traceback",
    "stacktrace",
    "rawresponse",
    "rawrequest",
    "toolarguments",
    "toolresult",
    "exceptionmessage",
})


SECRET_PATTERNS = (
    # Authorization credentials
    re.compile(
        r"\b(?:Bearer|Basic)\s+[A-Za-z0-9+/=_\-.]+",
        re.IGNORECASE,
    ),

    # Common API token formats
    re.compile(
        r"\b(?:gsk_|sk-|ghp_|gho_|ghu_|ghs_|github_pat_)"
        r"[A-Za-z0-9_\-]{8,}"
    ),

    # Google API keys
    re.compile(
        r"\bAIza[A-Za-z0-9_\-]{20,}"
    ),

    # AWS access key identifiers
    re.compile(
        r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    ),

    # JWT credentials
    re.compile(
        r"\beyJ[A-Za-z0-9_\-]+\."
        r"[A-Za-z0-9_\-]+\."
        r"[A-Za-z0-9_\-]+"
    ),

    # Embedded username/password in connection URLs
    re.compile(
        r"[A-Za-z][A-Za-z0-9+.\-]*://"
        r"[^/\s@]+@"
    ),

    # Inline credential assignments
    re.compile(
        r"""(?i)\b(?:api[_-]?key|password|passwd|"""
        r"""secret|access[_-]?token|refresh[_-]?token|"""
        r"""authorization|client[_-]?secret)"""
        r"""\s*["']?\s*[:=]\s*"""
        r"""(?:"[^"]*"|'[^']*'|[^\s&,;]+)"""
    ),
)


def is_sensitive_key(key: str) -> bool:
    """Detect sensitive metadata keys."""

    if type(key) is not str:
        return True

    if len(key) > MAX_KEY_LENGTH:
        return True

    normalized = re.sub(
        r"[^a-z0-9]",
        "",
        key.casefold(),
    )

    return any(
        marker in normalized
        for marker in SENSITIVE_KEY_MARKERS
    )


def redact_text(value: str) -> str:
    """Redact known credential patterns in bounded text."""

    if type(value) is not str:
        return UNSUPPORTED

    # Drop oversized strings rather than preserving
    # fragments of potentially sensitive credentials.
    if len(value) > MAX_STRING_LENGTH:
        return TRUNCATED

    if "PRIVATE KEY" in value.upper():
        return REDACTED

    for pattern in SECRET_PATTERNS:
        if pattern.search(value):
            return REDACTED

    # Prevent control characters from reaching logs.
    return "".join(
        character
        if character.isprintable()
        else " "
        for character in value
    )


def redact_metadata(value: object) -> object:
    """Return detached, bounded and sanitized metadata."""

    active_containers: set[int] = set()
    remaining_nodes = MAX_TOTAL_NODES

    def sanitize(item: object, depth: int) -> object:
        nonlocal remaining_nodes

        if remaining_nodes <= 0:
            return TRUNCATED

        remaining_nodes -= 1

        if depth > MAX_DEPTH:
            return TRUNCATED

        if item is None or type(item) is bool:
            return item

        if type(item) is int:
            if item.bit_length() > 64:
                return TRUNCATED
            return item

        if type(item) is float:
            if not math.isfinite(item):
                return UNSUPPORTED
            return item

        if type(item) is str:
            return redact_text(item)

        if type(item) not in (dict, list, tuple):
            return UNSUPPORTED

        identity = id(item)

        if identity in active_containers:
            return CIRCULAR

        active_containers.add(identity)

        try:
            if type(item) is dict:
                result = {}

                for index, (key, nested) in enumerate(
                    item.items()
                ):
                    if (
                        index >= MAX_ITEMS
                        or remaining_nodes <= 0
                    ):
                        result["__truncated__"] = True
                        break

                    if (
                        type(key) is not str
                        or len(key) > MAX_KEY_LENGTH
                    ):
                        continue

                    safe_key = redact_text(key)

                    if safe_key in (
                        REDACTED,
                        TRUNCATED,
                        UNSUPPORTED,
                    ):
                        continue

                    if safe_key in result:
                        continue

                    if is_sensitive_key(key):
                        result[safe_key] = REDACTED
                    else:
                        result[safe_key] = sanitize(
                            nested,
                            depth + 1,
                        )

                return result

            result = []

            for index, nested in enumerate(item):
                if (
                    index >= MAX_ITEMS
                    or remaining_nodes <= 0
                ):
                    result.append(TRUNCATED)
                    break

                result.append(
                    sanitize(nested, depth + 1)
                )

            return result

        finally:
            active_containers.remove(identity)

    return sanitize(value, 0)
