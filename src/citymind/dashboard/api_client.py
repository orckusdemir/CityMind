"""Read-only dashboard client for CITYMIND API."""

from uuid import UUID

import httpx

from citymind.dashboard.config import DashboardConfig


class DashboardAPIError(RuntimeError):
    """Safe dashboard API error."""


class CityMindAPIClient:

    ALLOWED_ENDPOINTS = frozenset({
        "/health",
        "/ready",
        "/api/v1/measurements",
        "/api/v1/anomalies",
        "/api/v1/incidents",
        "/api/v1/investigations",
        "/api/v1/metrics",
        "/api/v1/evaluations",
        "/api/v1/dashboard/summary",
    })

    def __init__(self, config: DashboardConfig):
        self.config = config

    def _get(self, path: str, params=None) -> dict:

        incident_prefix = "/api/v1/incidents/"

        incident_id = (
            path.removeprefix(incident_prefix)
            if path.startswith(incident_prefix)
            else ""
        )

        valid_incident_path = (
            incident_id.isascii()
            and incident_id.isdecimal()
            and 1 <= len(incident_id) <= 19
            and 1 <= int(incident_id) <= 2**63 - 1
        )

        valid_investigation_path = False

        prefix = "/api/v1/investigations/"

        if path.startswith(prefix):

            identifier = path.removeprefix(prefix)

            try:
                valid_investigation_path = (
                    len(identifier) == 36
                    and str(UUID(identifier)) == identifier
                )

            except ValueError:
                pass

        if (
            path not in self.ALLOWED_ENDPOINTS
            and not valid_incident_path
            and not valid_investigation_path
        ):
            raise DashboardAPIError(
                "API endpoint is not permitted"
            )

        try:

            with httpx.Client(
                base_url=self.config.api_url,
                headers={
                    "X-API-Key": self.config.api_key,
                    "Accept": "application/json",
                },
                timeout=self.config.timeout_seconds,
                follow_redirects=False,
                trust_env=False,
            ) as client:

                response = client.get(
                    path,
                    params=params,
                )

        except httpx.RequestError:
            raise DashboardAPIError(
                "CITYMIND backend is unavailable"
            ) from None

        errors = {
            401: "Dashboard authentication failed",
            403: "Dashboard permission denied",
            404: "Requested record not found",
            429: "API rate limit reached",
            503: "CITYMIND service unavailable",
        }

        if response.status_code != 200:
            raise DashboardAPIError(
                errors.get(
                    response.status_code,
                    "CITYMIND API request failed",
                )
            )

        try:
            result = response.json()

        except ValueError:
            raise DashboardAPIError(
                "Invalid API response"
            ) from None

        if not isinstance(result, dict):
            raise DashboardAPIError(
                "Unexpected API response format"
            )

        return result

    def health(self):
        return self._get("/health")

    def readiness(self):
        return self._get("/ready")

    def measurements(self, limit=100):
        return self._get(
            "/api/v1/measurements",
            {"limit": limit},
        )

    def anomalies(self):
        return self._get("/api/v1/anomalies")

    def incidents(self, limit=20):
        return self._get(
            "/api/v1/incidents",
            {"limit": limit},
        )

    def metrics(self):
        return self._get("/api/v1/metrics")

    def evaluations(self):
        return self._get("/api/v1/evaluations")

    def summary(self):
        return self._get(
            "/api/v1/dashboard/summary"
        )


    def incident(self, incident_id: int):

        if (
            type(incident_id) is not int
            or not 1 <= incident_id <= 2**63 - 1
        ):
            raise DashboardAPIError(
                "Invalid incident identifier"
            )

        return self._get(
            f"/api/v1/incidents/{incident_id}"
        )


    def investigations(self, limit=20):

        return self._get(
            "/api/v1/investigations",
            {"limit": limit},
        )

    def investigation(self, investigation_id):

        try:
            identifier = str(UUID(str(investigation_id)))

        except ValueError:
            raise DashboardAPIError(
                "Invalid investigation identifier"
            ) from None

        return self._get(
            f"/api/v1/investigations/{identifier}"
        )
