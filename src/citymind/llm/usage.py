"""Validated provider-reported token usage."""

from dataclasses import dataclass


MAX_USAGE_TOKENS = 10_000_000


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """Token counts reported by an LLM provider."""

    input_tokens: int
    output_tokens: int
    total_tokens: int

    def __post_init__(self) -> None:

        for value in (
            self.input_tokens,
            self.output_tokens,
            self.total_tokens,
        ):
            if (
                type(value) is not int
                or not 0 <= value <= MAX_USAGE_TOKENS
            ):
                raise ValueError("Invalid token usage")

        if self.total_tokens != (
            self.input_tokens + self.output_tokens
        ):
            raise ValueError("Inconsistent token usage")

    def to_metadata(self) -> dict:
        """Return safe numeric observability metadata."""

        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
        }


@dataclass(frozen=True, slots=True)
class GenerationResult:
    """Generated text and optional provider usage."""

    text: str
    usage: TokenUsage | None = None

    def __post_init__(self) -> None:
        if type(self.text) is not str:
            raise ValueError("Invalid generation text")

        if self.usage is not None and (
            type(self.usage) is not TokenUsage
        ):
            raise ValueError("Invalid generation usage")
