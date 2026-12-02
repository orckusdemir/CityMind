"""Historical PM2.5 measurement endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query

from citymind.api.schemas import MeasurementListResponse
from citymind.api.services.measurements import list_measurements


router = APIRouter(
    prefix="/measurements",
    tags=["Measurements"],
)


@router.get(
    "",
    response_model=MeasurementListResponse,
)
def measurements(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    records = list_measurements(limit=limit)

    return MeasurementListResponse(
        count=len(records),
        measurements=records,
    )
