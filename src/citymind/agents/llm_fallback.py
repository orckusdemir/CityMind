"""Safe advisory investigation failure handling."""

from citymind.agents.llm_investigation import (
    run_llm_investigation,
)
from citymind.runtime import RuntimeLimitExceeded
from citymind.runtime.context import get_active_budget


def run_safe_llm_investigation(
    state,
    llm_provider,
    embedding_provider,
    persist_directory="chroma",
    db_path=None,
) -> dict:

    budget = get_active_budget()

    try:
        if budget is not None:
            budget.ensure_active()

        result = run_llm_investigation(
            state,
            llm_provider,
            embedding_provider,
            persist_directory,
            db_path=db_path,
        )

        if budget is not None:
            budget.ensure_active()

        return {
            "llm_status": "completed",
            "llm_investigation": result.model_dump(
                mode="json"
            ),
        }

    except RuntimeLimitExceeded:
        raise

    except Exception:
        if budget is not None:
            budget.ensure_active()

        return {
            "llm_status": "unavailable",
            "llm_investigation": None,
        }
