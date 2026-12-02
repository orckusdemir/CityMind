"""Versioned CITYMIND REST API router."""

from fastapi import APIRouter

from citymind.api.routers import (
    measurements,
    anomalies,
    incidents,
    investigations,
    observability,
)


api_router = APIRouter(prefix="/api/v1")

api_router.include_router(measurements.router)
api_router.include_router(anomalies.router)
api_router.include_router(incidents.router)
api_router.include_router(investigations.router)
api_router.include_router(observability.router)
