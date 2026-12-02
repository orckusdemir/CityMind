"""Local rotating storage for structured audit records."""

import logging
import os
import stat

from logging.handlers import RotatingFileHandler
from pathlib import Path


DEFAULT_AUDIT_DIRECTORY = Path("data/audit")

MAX_LOG_BYTES = 5 * 1024 * 1024
BACKUP_COUNT = 5


class AuditStorageError(RuntimeError):
    """Sanitized audit storage failure."""


class SecureRotatingFileHandler(RotatingFileHandler):
    """Rotating handler with restrictive file permissions."""

    def _open(self):
        flags = (
            os.O_WRONLY
            | os.O_CREAT
            | os.O_APPEND
            | os.O_NOFOLLOW
            | os.O_NONBLOCK
        )

        fd = os.open(
            self.baseFilename,
            flags,
            0o600,
        )

        try:
            info = os.fstat(fd)

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or info.st_uid != os.getuid()
            ):
                raise AuditStorageError(
                    "Invalid audit storage file"
                )

            os.fchmod(fd, 0o600)

            return os.fdopen(
                fd,
                "a",
                encoding="utf-8",
            )

        except BaseException:
            os.close(fd)
            raise

    def handleError(self, record):
        # Never print the original record or traceback.
        raise AuditStorageError(
            "Unable to write audit record"
        ) from None


def create_audit_handler(
    directory: Path = DEFAULT_AUDIT_DIRECTORY,
) -> logging.Handler:
    """Initialize local persistent audit storage."""

    directory = Path(directory)

    try:
        directory.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        info = directory.lstat()

        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_uid != os.getuid()
        ):
            raise AuditStorageError(
                "Invalid audit directory"
            )

        directory.chmod(0o700)

        handler = SecureRotatingFileHandler(
            filename=directory / "audit.jsonl",
            maxBytes=MAX_LOG_BYTES,
            backupCount=BACKUP_COUNT,
            encoding="utf-8",
            delay=False,
        )

        handler.setFormatter(
            logging.Formatter("%(message)s")
        )

        handler.setLevel(logging.INFO)

        return handler

    except (OSError, ValueError):
        raise AuditStorageError(
            "Unable to initialize audit storage"
        ) from None
