"""Bounded batch normalization with record isolation."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from citymind.ingestion.izmir_municipality import (
    IzmirDataError,
    MAX_RECORDS,
    build_source_url,
)

from citymind.ingestion.izmir_normalizer import (
    normalize_observation,
)

from citymind.ingestion.observation_schema import (
    NormalizedAirQualityObservation,
)

from citymind.ingestion.observation_identity import (
    observation_identity,
)

from citymind.ingestion.observation_comparison import (
    compare_observations,
)


@dataclass(frozen=True, slots=True)
class BatchIssue:

    record_index: int

    code: Literal[
        "record_rejected",
        "duplicate_observation",
        "conflicting_observation",
    ]

    observation_id: str | None = None


@dataclass(frozen=True, slots=True)
class BatchResult:

    total_records: int

    observations: tuple[
        NormalizedAirQualityObservation, ...
    ]

    issues: tuple[BatchIssue, ...]

    @property
    def accepted_count(self) -> int:
        return len(self.observations)

    @property
    def rejected_count(self) -> int:
        return sum(
            issue.code == "record_rejected"
            for issue in self.issues
        )

    @property
    def duplicate_count(self) -> int:
        return sum(
            issue.code == "duplicate_observation"
            for issue in self.issues
        )

    @property
    def conflict_count(self) -> int:
        return sum(
            issue.code == "conflicting_observation"
            for issue in self.issues
        )


def normalize_batch(
    payload: object,
    *,
    requested_date: date,
    retrieved_at: datetime,
) -> BatchResult:
    """Normalize records and exclude conflicting groups."""

    build_source_url(requested_date)

    if (
        type(retrieved_at) is not datetime
        or retrieved_at.tzinfo is None
        or retrieved_at.utcoffset() is None
    ):
        raise IzmirDataError(
            "Retrieval timestamp must be timezone-aware"
        )

    if type(payload) is not list:
        raise IzmirDataError(
            "Expected a JSON array"
        )

    if len(payload) > MAX_RECORDS:
        raise IzmirDataError(
            "Response record limit exceeded"
        )

    groups: dict[
        str,
        list[
            tuple[int, NormalizedAirQualityObservation]
        ],
    ] = {}

    issues: list[BatchIssue] = []

    for index, record in enumerate(payload):

        try:
            observation = normalize_observation(
                record,
                requested_date=requested_date,
                retrieved_at=retrieved_at,
            )

        except IzmirDataError:

            issues.append(
                BatchIssue(
                    record_index=index,
                    code="record_rejected",
                )
            )

            continue

        identity = observation_identity(
            observation
        )

        groups.setdefault(identity, []).append(
            (index, observation)
        )

    accepted = []

    for identity, group in groups.items():

        first_index, first = group[0]

        has_conflict = any(
            compare_observations(first, candidate)
            == "conflict"
            for _, candidate in group[1:]
        )

        if has_conflict:

            for index, _ in group:

                issues.append(
                    BatchIssue(
                        record_index=index,
                        code="conflicting_observation",
                        observation_id=identity,
                    )
                )

            continue

        accepted.append((first_index, first))

        for index, _ in group[1:]:

            issues.append(
                BatchIssue(
                    record_index=index,
                    code="duplicate_observation",
                    observation_id=identity,
                )
            )

    accepted.sort(key=lambda item: item[0])

    issues.sort(
        key=lambda issue: issue.record_index
    )

    result = BatchResult(
        total_records=len(payload),
        observations=tuple(
            observation
            for _, observation in accepted
        ),
        issues=tuple(issues),
    )

    if (
        result.accepted_count
        + result.rejected_count
        + result.duplicate_count
        + result.conflict_count
        != result.total_records
    ):
        raise RuntimeError(
            "Batch accounting invariant violated"
        )

    return result
