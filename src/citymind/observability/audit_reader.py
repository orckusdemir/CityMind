"""Bounded read-only access to local audit records."""

import json
import os
import stat

from pathlib import Path

from citymind.audit.storage import (
    DEFAULT_AUDIT_DIRECTORY,
    MAX_LOG_BYTES,
    BACKUP_COUNT,
)

MAX_LINE_BYTES = 64 * 1024
MAX_RECORDS = 100_000


def read_audit_records(
    directory: Path = DEFAULT_AUDIT_DIRECTORY,
) -> dict:
    """Read bounded audit history without exposing raw errors."""

    directory = Path(directory)

    records = []
    seen = set()
    invalid = 0
    duplicates = 0
    unavailable = 0
    truncated = False

    names = ["audit.jsonl"] + [
        f"audit.jsonl.{index}"
        for index in range(1, BACKUP_COUNT + 1)
    ]

    for name in names:
        path = directory / name

        try:
            fd = os.open(
                path,
                os.O_RDONLY
                | os.O_NOFOLLOW
                | os.O_NONBLOCK,
            )
        except FileNotFoundError:
            continue
        except OSError:
            unavailable += 1
            continue

        try:
            with os.fdopen(fd, "rb") as stream:
                info = os.fstat(stream.fileno())

                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.getuid()
                    or info.st_nlink != 1
                    or info.st_mode & 0o077
                    or info.st_size > MAX_LOG_BYTES
                ):
                    unavailable += 1
                    continue

                remaining = info.st_size

                while remaining > 0:
                    line = stream.readline(
                        min(MAX_LINE_BYTES + 1, remaining)
                    )

                    if not line:
                        break

                    remaining -= len(line)

                    if (
                        len(line) > MAX_LINE_BYTES
                        or not line.endswith(b"\n")
                    ):
                        invalid += 1

                        while (
                            not line.endswith(b"\n")
                            and remaining > 0
                        ):
                            line = stream.readline(
                                min(MAX_LINE_BYTES, remaining)
                            )

                            if not line:
                                break

                            remaining -= len(line)

                        continue

                    try:
                        record = json.loads(line)

                        if type(record) is not dict:
                            raise ValueError

                        event_id = record.get("event_id")

                        from citymind.audit.schemas import (
                            validate_identifier,
                        )

                        validate_identifier(event_id)

                    except (
                        ValueError,
                        UnicodeError,
                        RecursionError,
                    ):
                        invalid += 1
                        continue

                    if event_id in seen:
                        duplicates += 1
                        continue

                    seen.add(event_id)
                    records.append(record)

                    if len(records) >= MAX_RECORDS:
                        truncated = True
                        break

        except OSError:
            unavailable += 1

        if truncated:
            break

    return {
        "records": records,
        "invalid_records": invalid,
        "duplicate_records": duplicates,
        "unavailable_files": unavailable,
        "truncated": truncated,
    }
