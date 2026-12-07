"""Controlled agentic investigation endpoint."""

import logging
import os
import sqlite3

from threading import BoundedSemaphore
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from citymind.agents.coordinator import route_after_coordination
from citymind.api.schemas import PM25Measurement
from citymind.api.security import require_operator
from citymind.investigation.records import InvestigationRecord, snapshot_evidence
from citymind.investigation.repository import (
    get_investigation,
    list_investigations,
    save_investigation,
)
from citymind.runtime.errors import RuntimeLimitExceeded


router = APIRouter(
    prefix="/investigations",
    tags=["Investigations"],
)

_execution_slot = BoundedSemaphore(1)
_logger = logging.getLogger(__name__)
_HISTORY_ELIGIBLE_STOP_REASONS = frozenset({
    "round_limit_reached", "evidence_limit_reached", "no_additional_source",
})


def _safe_stop_history_record(result: object) -> InvestigationRecord | None:
    """Project a completed safe stop from the internal operational graph."""
    if (
        not isinstance(result, dict)
        or route_after_coordination(result) != "investigate"
        or result.get("decision") != "insufficient_evidence"
        or result.get("investigation_status") != "insufficient"
        or result.get("investigation_stop_reason") not in _HISTORY_ELIGIBLE_STOP_REASONS
        or "incident_id" in result
        or "memory_status" in result
    ):
        return None

    from citymind.investigation.evaluator import assess_gaps, evaluate_initial_evidence
    from citymind.investigation.reporting import investigation_stop_node

    required = evaluate_initial_evidence(result).gaps
    evidence = result.get("investigation_evidence")
    if "independent_measurement" not in required or not isinstance(evidence, list):
        return None

    assessments = assess_gaps(required, evidence)
    remaining = [gap for gap, status in assessments.items() if status != "resolved"]
    if (
        assessments["independent_measurement"] != "unavailable"
        or result.get("investigation_gap_assessments") != assessments
        or result.get("investigation_gaps") != remaining
        or result.get("report") != investigation_stop_node(result)["report"]
    ):
        return None

    report = result["report"]
    investigation = report["investigation"]
    return InvestigationRecord(
        measurement_origin="user_supplied",
        measurement_value=report["value"],
        measured_at=result["quality_result"]["measured_at"],
        status=investigation["status"],
        rounds=investigation["rounds"],
        decision=report["decision"],
        severity=report["severity"],
        data_status=report["data_status"],
        stop_reason=investigation["stop_reason"],
        attempted_sources=tuple(investigation["attempted_sources"]),
        remaining_gaps=tuple(investigation["remaining_gaps"]),
        evidence=tuple(snapshot_evidence(item) for item in evidence),
        incident_id=None,
    )


def _safe_stop_history_receipt(result: object) -> dict[str, str]:
    record = _safe_stop_history_record(result)
    if record is None:
        return {"history_status": "not_applicable"}

    try:
        history_id = save_investigation(record)
    except (OSError, sqlite3.DatabaseError) as error:
        if isinstance(error, OSError):
            reason = "filesystem_error"
        elif isinstance(error, sqlite3.OperationalError):
            reason = "sqlite_operational_error"
        elif type(error) is sqlite3.DatabaseError:
            reason = "sqlite_database_error"
        else:
            raise

        _logger.warning("Investigation history write unavailable (%s)", reason)
        return {"history_status": "unavailable"}

    if history_id != str(record.investigation_id):
        raise RuntimeError("Unexpected investigation history receipt")
    return {"history_status": "saved", "history_id": history_id}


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
            **_safe_stop_history_receipt(result),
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
