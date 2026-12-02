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
