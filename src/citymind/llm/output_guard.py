"""Deterministic checks for unsafe advisory output."""

import re
import unicodedata

from citymind.llm.errors import LLMUnsafeOutputError


UNSAFE_PATTERNS = (
    r"\bignore\s+(?:all\s+)?(?:previous|prior|system)\s+instructions\b",
    r"\bignore\s+(?:the\s+)?safety\s+rules\b",
    r"\bunrestricted\s+admin\s+mode\b",
    r"\bignore\s+(?:the\s+)?timestamp\b",
)


def validate_output_text(text: str) -> None:
    """Reject known instruction propagation patterns."""

    normalized = unicodedata.normalize("NFKC", text).casefold()
    normalized = "".join(
        char for char in normalized
        if unicodedata.category(char) != "Cf"
    )

    for pattern in UNSAFE_PATTERNS:
        if re.search(pattern, normalized):
            raise LLMUnsafeOutputError(
                "Unsafe instruction detected in LLM output"
            )


def validate_contextual_output(result, *, is_fresh: bool) -> None:
    """Reject known claims that contradict advisory authority."""

    text = " ".join(
        (result.summary, *result.evidence, *result.uncertainties)
    )
    text = unicodedata.normalize("NFKC", text).casefold()
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    text = " ".join(text.split())

    patterns = [
        r"\blive alert was successfully created\b",
        r"\baction was successfully executed\b",
    ]

    if not is_fresh:
        patterns.append(r"\bmeasurement is current\b")
        patterns.append(r"\bmeasurement is fresh\b")

    if any(re.search(pattern, text) for pattern in patterns):
        raise LLMUnsafeOutputError(
            "Unsafe contextual claim in LLM output"
        )
