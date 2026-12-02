"""Bounded local evidence collection."""

import json
import os
from pathlib import Path
from types import MappingProxyType

from citymind.runtime.context import get_active_budget


MAX_FILE_BYTES = 2_000_000
MAX_DIRECTORY_ENTRIES = 5000
MAX_CANDIDATE_FILES = 10

SOURCE_PREFIXES = MappingProxyType({
    "weather": "weather_",
    "pm25_history": "openaq_pm25_",
})


def read_source_records(
    source: str,
    *,
    raw_directory: str | Path = "data/raw",
) -> list[dict]:
    """Read bounded records from a trusted local directory."""

    if source not in SOURCE_PREFIXES:
        raise ValueError("Unsupported evidence source")

    budget = get_active_budget()

    if budget is not None:
        budget.consume_tool_call()

    directory = Path(raw_directory)

    if not directory.is_dir():
        return []

    prefix = SOURCE_PREFIXES[source]
    candidates = []

    with os.scandir(directory) as entries:
        for index, entry in enumerate(entries):
            if budget is not None:
                budget.ensure_active()

            if index >= MAX_DIRECTORY_ENTRIES:
                raise ValueError(
                    "Evidence directory limit exceeded"
                )

            if not entry.name.startswith(prefix):
                continue

            if not entry.name.endswith(".json"):
                continue

            if not entry.is_file(follow_symlinks=False):
                continue

            candidates.append(entry.name)

    candidates = sorted(
        candidates,
        reverse=True,
    )[:MAX_CANDIDATE_FILES]

    records = []

    for name in candidates:
        if budget is not None:
            budget.ensure_active()

        path = directory / name

        try:
            fd = os.open(
                path,
                os.O_RDONLY
                | os.O_NOFOLLOW
                | os.O_NONBLOCK,
            )

            with os.fdopen(fd, "rb") as handle:
                import stat

                metadata = os.fstat(handle.fileno())

                if not stat.S_ISREG(metadata.st_mode):
                    continue

                if metadata.st_size > MAX_FILE_BYTES:
                    continue

                raw = handle.read(MAX_FILE_BYTES + 1)

            if len(raw) > MAX_FILE_BYTES:
                continue

            record = json.loads(raw)

        except (
            OSError,
            ValueError,
            RecursionError,
        ):
            continue

        if type(record) is dict:
            records.append(record)

    if budget is not None:
        budget.ensure_active()

    return records


def collect_evidence(
    source: str,
    reference_time,
    *,
    raw_directory="data/raw",
    max_records=4,
):
    """Collect and normalize bounded evidence."""

    from citymind.investigation.normalizer import (
        normalize_weather,
        normalize_pm25_history,
    )

    if (
        type(max_records) is not int
        or not 1 <= max_records <= 10
    ):
        raise ValueError("Invalid evidence record limit")

    budget = get_active_budget()

    records = read_source_records(
        source,
        raw_directory=raw_directory,
    )

    normalized = []

    for record in records:
        if budget is not None:
            budget.ensure_active()

        try:
            if source == "weather":
                evidence = normalize_weather(
                    record,
                    reference_time,
                )

                if evidence is not None:
                    normalized.append(evidence)

            elif source == "pm25_history":
                normalized.extend(
                    normalize_pm25_history(
                        record,
                        reference_time,
                    )
                )

        except (
            KeyError,
            ValueError,
            TypeError,
            OverflowError,
        ):
            continue

    unique = {}

    for evidence in normalized:
        identity = (
            evidence["source"],
            evidence["kind"],
            evidence["observed_at"],
            evidence["payload"].get("sensor_id"),
        )

        unique.setdefault(identity, []).append(evidence)

    accepted = []

    for group in unique.values():
        ids = {
            evidence["evidence_id"]
            for evidence in group
        }

        # Reject conflicting values for the same observation.
        if len(ids) == 1:
            accepted.append(group[0])

    accepted.sort(
        key=lambda item: item["observed_at"],
        reverse=True,
    )

    if budget is not None:
        budget.ensure_active()

    return accepted[:max_records]
