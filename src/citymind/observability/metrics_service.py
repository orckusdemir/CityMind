"""Dashboard-ready local operational metrics."""

import json

from datetime import datetime, timezone
from pathlib import Path

from citymind.audit.storage import DEFAULT_AUDIT_DIRECTORY
from citymind.observability.audit_reader import (
    read_audit_records,
)
from citymind.observability.metrics import (
    aggregate_metrics,
)


def get_operational_metrics(
    directory: Path = DEFAULT_AUDIT_DIRECTORY,
) -> dict:
    """Return a local metrics snapshot."""

    source = read_audit_records(directory)

    report = aggregate_metrics(
        source.pop("records")
    )

    report["generated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    report["data_quality"] = source

    report["scope"] = (
        "available_local_audit_history"
    )

    return report


def get_dashboard_metrics() -> dict:
    """Combine operational and historical quality metrics."""

    from citymind.observability.evaluation_metrics import (
        load_evaluation_metrics,
    )

    return {
        "schema_version": "1.0",
        "generated_at": (
            datetime.now(timezone.utc).isoformat()
        ),
        "environment": "local_development",
        "operational": get_operational_metrics(),
        "evaluation": load_evaluation_metrics(),
    }


def main() -> None:
    print(
        json.dumps(
            get_dashboard_metrics(),
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
