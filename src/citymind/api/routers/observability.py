"""Operational and historical evaluation endpoints."""

from fastapi import APIRouter

from citymind.observability.metrics_service import (
    get_operational_metrics,
    get_dashboard_metrics,
)


router = APIRouter(tags=["Observability"])


@router.get("/metrics")
def operational_metrics():
    return get_operational_metrics()


@router.get("/evaluations")
def evaluation_metrics():
    return get_dashboard_metrics()["evaluation"]


@router.get("/dashboard/summary")
def dashboard_summary():
    return get_dashboard_metrics()
