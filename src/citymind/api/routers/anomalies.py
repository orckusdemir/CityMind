from fastapi import Depends
from citymind.api.security import require_operator

"""Deterministic PM2.5 anomaly analysis endpoints."""

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from citymind.api.schemas import (
    PM25Measurement,
    AnomalyResponse,
)
from citymind.api.services.measurements import list_measurements
from citymind.detection.anomaly import detect_pm25_anomaly


router = APIRouter(
    prefix="/anomalies",
    tags=["Anomalies"],
)


@router.post(
    "/analyze",
    dependencies=[Depends(require_operator)],
    response_model=AnomalyResponse,
)
def analyze_measurement(measurement: PM25Measurement):

    # An aware timestamp can still fall outside the representable UTC range.
    try:
        measurement.measured_at.astimezone(timezone.utc)
    except OverflowError:
        raise HTTPException(
            status_code=422,
            detail="Request validation failed",
        ) from None

    result = detect_pm25_anomaly(
        measurement.to_core_measurement(),
    )

    return AnomalyResponse.model_validate(result)


@router.get("")
def recent_anomalies(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    measurements = list_measurements(limit=100)

    now = datetime.now(timezone.utc)

    anomalies = []

    for measurement in measurements:
        result = detect_pm25_anomaly(
            measurement.to_core_measurement(),
            now=now,
        )

        if result["is_anomaly"]:
            anomalies.append({
                "measurement": measurement.model_dump(
                    mode="json"
                ),
                "analysis": AnomalyResponse.model_validate(
                    result
                ).model_dump(mode="json"),
            })

    anomalies = anomalies[:limit]

    return {
        "count": len(anomalies),
        "anomalies": anomalies,
        "live_alert_created": False,
    }
