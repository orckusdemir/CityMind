"""CITYMIND Ragas retrieval evaluation."""

from ragas import SingleTurnSample
from ragas.metrics import (
    IDBasedContextPrecision,
    IDBasedContextRecall,
)


async def evaluate_ragas_retrieval(results):
    precision = IDBasedContextPrecision()
    recall = IDBasedContextRecall()
    evaluated = []

    for row in results:
        sample = SingleTurnSample(
            retrieved_context_ids=row["retrieved_ids"],
            reference_context_ids=row["expected_ids"],
        )

        evaluated.append({
            **row,
            "ragas_context_precision":
                await precision.single_turn_ascore(sample),
            "ragas_context_recall":
                await recall.single_turn_ascore(sample),
        })

    return evaluated
