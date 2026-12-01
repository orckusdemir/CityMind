"""Safe advisory investigation failure handling."""

from citymind.agents.llm_investigation import run_llm_investigation


def run_safe_llm_investigation(
    state,
    llm_provider,
    embedding_provider,
    persist_directory="chroma",
    db_path=None,
) -> dict:
    """Isolate advisory failures from deterministic decisions."""

    try:
        result = run_llm_investigation(
            state,
            llm_provider,
            embedding_provider,
            persist_directory,
            db_path=db_path,
        )

        return {
            "llm_status": "completed",
            "llm_investigation": result.model_dump(mode="json"),
        }

    except Exception:
        return {
            "llm_status": "unavailable",
            "llm_investigation": None,
        }
