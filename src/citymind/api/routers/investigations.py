from fastapi import Depends
from citymind.api.security import require_operator

"""Controlled agentic investigation endpoint."""

import os

from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException

from citymind.api.schemas import PM25Measurement
from citymind.runtime.errors import RuntimeLimitExceeded


router = APIRouter(
    prefix="/investigations",
    tags=["Investigations"],
)

_execution_slot = BoundedSemaphore(1)


@router.post(
    "",
    dependencies=[Depends(require_operator)],
)
def run_investigation(measurement: PM25Measurement):

    if os.getenv(
        "CITYMIND_API_INVESTIGATIONS_ENABLED",
        "false",
    ) != "true":
        raise HTTPException(
            status_code=503,
            detail="Investigation execution is disabled",
        )

    if not _execution_slot.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Investigation already running",
        )

    try:
        from citymind.agents.graph import build_citymind_graph

        graph = build_citymind_graph(
            llm_provider=None,
            embedding_provider=None,
            enable_tools=False,
            enable_actions=False,
            enable_replanning=True,
        )

        result = graph.invoke({
            "measurement": measurement.to_core_measurement(),
        })

        public_fields = (
            "coordination_status",
            "monitoring_status",
            "quality_result",
            "analysis",
            "decision",
            "report",
            "investigation_status",
            "investigation_round",
            "investigation_gaps",
            "investigation_stop_reason",
            "investigation_attempted_sources",
            "investigation_evidence",
            "memory_status",
            "incident_id",
        )

        return {
            "execution_mode": "offline",
            "measurement_origin": "user_supplied",
            "llm_enabled": False,
            "live_alert_created": False,
            "result": {
                key: result[key]
                for key in public_fields
                if key in result
            },
        }

    except RuntimeLimitExceeded:
        raise HTTPException(
            status_code=503,
            detail="Investigation runtime limit reached",
        ) from None

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Investigation execution failed",
        ) from None

    finally:
        _execution_slot.release()


# Read-only investigation history.

import sqlite3

from uuid import UUID

from fastapi import Query

from citymind.investigation.repository import (
    get_investigation,
    list_investigations,
)


@router.get("")
def investigation_history(
    limit: int = Query(default=20, ge=1, le=100),
):

    try:

        records = list_investigations(limit=limit)

        return {
            "count": len(records),
            "investigations": [
                record.model_dump(mode="json")
                for record in records
            ],
        }

    except (sqlite3.Error, OSError, ValueError):

        raise HTTPException(
            status_code=503,
            detail="Investigation history unavailable",
        ) from None


@router.get("/{investigation_id}")
def investigation_details(
    investigation_id: UUID,
):

    try:

        record = get_investigation(
            investigation_id
        )

    except (sqlite3.Error, OSError, ValueError):

        raise HTTPException(
            status_code=503,
            detail="Investigation record unavailable",
        ) from None

    if record is None:

        raise HTTPException(
            status_code=404,
            detail="Investigation not found",
        )

    return record.model_dump(mode="json")
