"""Validated autonomous investigation limits."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class InvestigationLimits:
    """Local limits within the global runtime budget."""

    max_rounds: int = 2
    max_evidence_records: int = 4

    def __post_init__(self) -> None:
        if (
            type(self.max_rounds) is not int
            or not 0 <= self.max_rounds <= 3
        ):
            raise ValueError(
                "Invalid investigation round limit"
            )

        if (
            type(self.max_evidence_records) is not int
            or not 1 <= self.max_evidence_records <= 10
        ):
            raise ValueError(
                "Invalid evidence record limit"
            )
