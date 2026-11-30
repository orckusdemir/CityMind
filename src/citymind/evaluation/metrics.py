"""Aggregate deterministic evaluation metrics."""


def summarize_results(results: list[dict]) -> dict:
    if not results:
        raise ValueError("No evaluation results")

    total = len(results)
    passed = sum(r["passed"] for r in results)
    fields = sorted(results[0]["checks"])

    return {
        "total_cases": total,
        "passed_cases": passed,
        "failed_cases": total - passed,
        "accuracy": round(passed / total, 4),
        "field_accuracy": {
            field: round(
                sum(r["checks"][field] for r in results) / total,
                4,
            )
            for field in fields
        },
        "failed_case_ids": [
            r["id"] for r in results if not r["passed"]
        ],
    }
