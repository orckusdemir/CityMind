"""Read-only incident history endpoints."""

import os
import sqlite3

from typing import Annotated

from fastapi import (
    APIRouter,
    HTTPException,
    Path,
    Query,
)

from citymind.api.schemas import (
    IncidentResponse,
    IncidentListResponse,
)
from citymind.memory.database import (
    get_incident,
    list_recent_incidents,
)


router = APIRouter(
    prefix="/incidents",
    tags=["Incidents"],
)


@router.get(
    "",
    response_model=IncidentListResponse,
)
def recent_incidents(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    try:
        records = list_recent_incidents(
            limit=limit,
            db_path=os.getenv(
                "CITYMIND_DB_PATH",
                "data/citymind_incidents.db",
            ),
        )

        incidents = [
            IncidentResponse.model_validate(record)
            for record in records
        ]

    except (sqlite3.Error, OSError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Incident storage unavailable",
        ) from None

    return IncidentListResponse(
        count=len(incidents),
        incidents=incidents,
    )


@router.get(
    "/{incident_id}",
    response_model=IncidentResponse,
)
def incident_detail(
    incident_id: Annotated[
        int,
        Path(ge=1, le=2**63 - 1),
    ],
):
    try:
        record = get_incident(
            incident_id,
            db_path=os.getenv(
                "CITYMIND_DB_PATH",
                "data/citymind_incidents.db",
            ),
        )

        incident = (
            IncidentResponse.model_validate(record)
            if record is not None
            else None
        )

    except (sqlite3.Error, OSError, ValueError):
        raise HTTPException(
            status_code=503,
            detail="Incident storage unavailable",
        ) from None

    if incident is None:
        raise HTTPException(
            status_code=404,
            detail="Incident not found",
        )

    return incident
