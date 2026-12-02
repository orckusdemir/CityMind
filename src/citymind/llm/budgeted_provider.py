"""Workflow-scoped LLM runtime enforcement."""

from citymind.llm.provider import LLMProvider

from citymind.llm.usage import GenerationResult


from citymind.audit.instrumentation import instrument_operation
from citymind.audit.schemas import AuditComponent
from citymind.llm.errors import LLMConfigurationError
from citymind.runtime import RuntimeBudget


class BudgetedLLMProvider:
    """Apply a shared workflow budget to LLM requests.

    Token reservations are conservative estimates,
    not provider-reported billing measurements.

    The underlying provider remains owned by the caller.
    """

    def __init__(
        self,
        provider: LLMProvider,
        budget: RuntimeBudget,
        *,
        max_output_tokens: int,
    ) -> None:

        if (
            type(max_output_tokens) is not int
            or not 1 <= max_output_tokens <= 4096
        ):
            raise LLMConfigurationError(
                "Invalid output token limit"
            )

        self._provider = provider
        self._budget = budget
        self._max_output_tokens = max_output_tokens

    @property
    def closed(self) -> bool:
        return self._provider.closed

    def close(self) -> None:
        """Do not close the caller-owned provider."""

    def __enter__(self):
        self._budget.ensure_active()
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ) -> bool:
        return False

    def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
    ) -> str:

        self._budget.ensure_active()

        if not isinstance(prompt, str) or not prompt.strip():
            raise LLMConfigurationError(
                "Invalid LLM prompt"
            )

        if system_prompt is not None and (
            not isinstance(system_prompt, str)
            or not system_prompt.strip()
        ):
            raise LLMConfigurationError(
                "Invalid system prompt"
            )

        try:
            input_estimate = (
                len(prompt.encode("utf-8"))
                + len((system_prompt or "").encode("utf-8"))
                + 128
            )
        except UnicodeEncodeError:
            raise LLMConfigurationError(
                "Invalid prompt encoding"
            ) from None

        reservation_amount = (
            input_estimate + self._max_output_tokens
        )

        self._budget.consume_llm_call()

        reservation_id = self._budget.reserve_tokens(
            reservation_amount
        )

        usage = None

        try:
            self._budget.ensure_active()

            from citymind.llm.groq_provider import (
                GroqProvider,
            )

            if type(self._provider) is GroqProvider:
                result = self._provider.generate_with_usage(
                    prompt,
                    system_prompt=system_prompt,
                )

                if type(result) is not GenerationResult:
                    raise LLMConfigurationError(
                        "Invalid generation result"
                    )

                response = result.text
                usage = result.usage

            else:
                response = self._provider.generate(
                    prompt,
                    system_prompt=system_prompt,
                )

        finally:
            if usage is None:
                self._budget.forfeit_tokens(
                    reservation_id
                )
            else:
                self._budget.settle_tokens(
                    reservation_id,
                    usage.total_tokens,
                )

        self._budget.ensure_active()

        return response


@instrument_operation(AuditComponent.LLM)
def runtime_generate(
    provider: LLMProvider,
    prompt: str,
    *,
    system_prompt: str | None = None,
) -> str:
    """Generate using the active workflow budget."""

    from citymind.runtime.context import get_active_budget

    budget = get_active_budget()

    if budget is None or isinstance(
        provider, BudgetedLLMProvider
    ):
        return provider.generate(
            prompt,
            system_prompt=system_prompt,
        )

    from citymind.llm.config import LLMConfig

    config = getattr(provider, "_config", None)

    if isinstance(config, LLMConfig):
        max_output_tokens = config.max_output_tokens
    else:
        max_output_tokens = 4096

    wrapped = BudgetedLLMProvider(
        provider,
        budget,
        max_output_tokens=max_output_tokens,
    )

    return wrapped.generate(
        prompt,
        system_prompt=system_prompt,
    )
