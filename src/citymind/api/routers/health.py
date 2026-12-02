"""Application readiness endpoint."""

import os

from pathlib import Path

from fastapi import APIRouter, Response

from citymind.api.schemas import ReadinessResponse
from citymind.memory.database import DEFAULT_DB_PATH


router = APIRouter(tags=["Health"])


@router.get(
    "/ready",
    response_model=ReadinessResponse,
)
def readiness(response: Response):
    data_directory = Path(DEFAULT_DB_PATH).parent

    checks = {
        "data_directory_accessible": (
            data_directory.is_dir()
            and os.access(
                data_directory,
                os.R_OK | os.W_OK | os.X_OK,
            )
        ),
        "application_initialized": True,
    }

    ready = all(checks.values())

    if not ready:
        response.status_code = 503

    return ReadinessResponse(
        status="ready" if ready else "not_ready",
        checks=checks,
    )
