"""Read historical evaluation metrics without running benchmarks."""

import json
import math

from pathlib import Path

DEFAULT_REPORT_DIRECTORY = Path("evaluation/reports")
MAX_REPORT_BYTES = 5 * 1024 * 1024

REPORT_NAMES = (
    "deterministic_report.json",
    "rag_report.json",
    "faithfulness_report.json",
    "hallucination_report.json",
    "safety_report.json",
    "tool_selection_report.json",
    "geval_improvement_report.json",
    "real_faithfulness_report.json",
    "real_hallucination_report.json",
    "real_geval_report.json",
)

COUNT_FIELDS = (
    "total_cases",
    "passed_cases",
    "failed_cases",
    "total_tests",
    "passed_tests",
    "failed_tests",
)

RATE_FIELDS = (
    "accuracy",
    "pass_rate",
    "recall_at_1",
    "recall_at_5",
    "reciprocal_rank",
    "ragas_context_precision",
    "ragas_context_recall",
    "preferred_tool_match_rate",
    "unnecessary_tool_selection_rate",
    "structured_output_validity",
    "permitted_selection_rate",
    "threshold",
)

FLAG_FIELDS = (
    "synthetic_data",
    "synthetic_responses",
    "synthetic_measurements",
    "citymind_generated_responses",
    "real_llm_evaluation",
    "llm_evaluated",
    "real_llm_injection_evaluated",
    "external_action_execution_evaluated",
    "tool_execution_evaluated",
    "passed",
)


def safe_metrics(data: dict) -> dict:
    """Extract approved numeric metrics and scope flags."""

    if type(data) is not dict:
        return {}

    result = {}

    for key in COUNT_FIELDS:
        value = data.get(key)

        if type(value) is int and 0 <= value <= 1_000_000:
            result[key] = value

    for key in RATE_FIELDS:
        value = data.get(key)

        if (
            type(value) in (int, float)
            and 0 <= value <= 1
            and math.isfinite(value)
        ):
            result[key] = value

    for key in FLAG_FIELDS:
        value = data.get(key)

        if type(value) is bool:
            result[key] = value

    total = result.get("total_cases")
    passed = result.get("passed_cases")
    failed = result.get("failed_cases")

    if (
        total is not None
        and total > 0
        and passed is not None
        and failed is not None
        and passed + failed == total
    ):
        result["pass_rate"] = round(passed / total, 4)

    return result


def load_evaluation_metrics(
    directory: Path = DEFAULT_REPORT_DIRECTORY,
) -> dict:
    """Load bounded, allowlisted historical report summaries."""

    directory = Path(directory)

    reports = {}
    unavailable = []

    for name in REPORT_NAMES:
        path = directory / name

        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError

            with path.open("rb") as stream:
                raw = stream.read(MAX_REPORT_BYTES + 1)

            if len(raw) > MAX_REPORT_BYTES:
                raise ValueError

            data = json.loads(raw)

            if type(data) is not dict:
                raise ValueError

            if (
                type(data.get("schema_version")) is not int
                or data["schema_version"] != 1
            ):
                raise ValueError

        except (
            OSError,
            ValueError,
            UnicodeError,
            RecursionError,
        ):
            unavailable.append(name)
            continue

        summary = safe_metrics(data)

        for section in ("metrics", "critical_safety"):
            values = safe_metrics(data.get(section))

            if values:
                summary[section] = values

        results = data.get("results")

        if type(results) is dict:
            groups = {}

            for group in ("measurement", "decision", "graph"):
                values = safe_metrics(results.get(group))

                if values:
                    groups[group] = values

            if groups:
                summary["results"] = groups

        reports[name.removesuffix(".json")] = summary

    return {
        "source": "historical_evaluation_reports",
        "live_evaluation": False,
        "expected_reports": len(REPORT_NAMES),
        "available_reports": len(reports),
        "unavailable_reports": unavailable,
        "reports": reports,
    }
