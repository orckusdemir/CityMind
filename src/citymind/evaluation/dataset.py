"""Load versioned evaluation datasets."""

import json
from pathlib import Path


def load_dataset(path: str | Path) -> dict:
    """Load and validate a golden dataset."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))

    if not isinstance(data, dict):
        raise ValueError("Invalid dataset")

    if data.get("schema_version") != 1:
        raise ValueError("Unsupported dataset version")

    cases = data.get("cases")

    if not isinstance(cases, list) or not cases:
        raise ValueError("Dataset has no cases")

    ids = [case["id"] for case in cases]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate scenario IDs")

    return data
