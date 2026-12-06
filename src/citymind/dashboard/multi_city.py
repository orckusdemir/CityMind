"""Isolated synthetic dashboard demonstration."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from citymind.city_registry import list_city_configs
from citymind.city_activation import CityActivationManager
from citymind.city_quota import CityQuotaManager, QuotaLimits
from citymind.city_execution import (
    CityExecutionInput,
    MultiCityExecutionManager,
)
from citymind.agents.multi_city import run_multi_city_agent
from citymind.ingestion.provider_interface import (
    ProviderId,
    ProviderRequest,
)
from citymind.ingestion.provider_license import (
    DataOrigin,
    DataUsagePurpose,
)
from citymind.tools.city_information import get_city_information


POLICY = {
    "origin": DataOrigin.SYNTHETIC_FIXTURE,
    "purpose": DataUsagePurpose.OFFLINE_TEST,
}


def city_catalog():
    return [
        get_city_information(config.city_id)
        for config in list_city_configs()
    ]


class OfflineDashboardDemo:

    def __init__(self):
        self._directory = TemporaryDirectory(
            prefix="citymind-demo-"
        )

        self.activation = CityActivationManager(**POLICY)

        self.quota = CityQuotaManager(
            Path(self._directory.name) / "quota.db",
            limits=QuotaLimits(
                global_daily=30,
                izmir_daily=10,
                vienna_daily=10,
                barcelona_daily=10,
            ),
            **POLICY,
        )

        self.manager = MultiCityExecutionManager(
            activation=self.activation,
            quota=self.quota,
        )

        self.sessions = {}

    def activate(self, city_id, minutes, *, now):
        session = self.activation.activate(
            city_id,
            now=now,
            duration_minutes=minutes,
            explicit_request=True,
        )

        self.sessions[city_id] = session
        return session

    def deactivate(self, city_id, *, now):
        status = self.activation.deactivate(
            city_id,
            now=now,
            explicit_request=True,
        )

        self.sessions.pop(city_id, None)
        return status

    def snapshot(self, *, now):
        rows = []

        for info in city_catalog():
            city_id = info["city_id"]

            status = self.activation.status(
                city_id, now=now
            )

            quota = self.quota.snapshot(
                city_id, now=now
            )

            session = self.sessions.get(city_id)

            remaining = (
                max(
                    0,
                    int(
                        (session.expires_at - now)
                        .total_seconds()
                    ),
                )
                if session is not None
                else None
            )

            rows.append({
                **info,
                "activation_status": status.value,
                "remaining_seconds": remaining,
                "city_used": quota.city_used,
                "city_limit": quota.city_limit,
                "global_used": quota.global_used,
                "global_limit": quota.global_limit,
                "available": quota.available,
            })

        return rows

    def run(self, *, now):
        """Run built-in synthetic fixtures only."""

        day = now.astimezone(
            timezone.utc
        ).date() - timedelta(days=3)

        izmir = [{
            "OlcumTarihi": day.isoformat() + "T00:00:00",
            "BolgeId": 6,
            "BolgeAdi": "Synthetic region",
            "OlcumDegeri": "11",
            "GazId": 1,
            "GazAdi": "PM10",
        }]

        barcelona = {
            "codi_ine": "08019",
            "codi_eoi": "TEST01",
            "nom_estacio": "Synthetic Station",
            "data": day.isoformat() + "T00:00:00.000",
            "contaminant": "NO2",
            "magnitud": "8",
            "unitats": "µg/m³",
        }

        for hour in range(1, 25):
            barcelona[f"h{hour:02d}"] = "12.5"

        from citymind.ingestion.vienna_csv_parser import (
            COLUMN_COUNT,
            EXPECTED_COLUMNS,
            EXPECTED_PERIODS,
            EXPECTED_UNITS,
            POLLUTANT_COLUMNS,
        )

        vienna_headers = [
            "Lumes;v2.10;04.12.26-13:30:00",
            ";".join(EXPECTED_COLUMNS),
            ";".join(EXPECTED_PERIODS),
            ";".join(EXPECTED_UNITS),
        ]

        row = [""] * COLUMN_COUNT
        row[0] = "TEST"

        for column in POLLUTANT_COLUMNS:
            row[column.timestamp_index] = (
                "04.12.2026, 13:30"
            )
            row[column.value_index] = "12,5"

        vienna_headers.append(";".join(row))

        vienna = (
            "\n".join(vienna_headers) + "\n"
        ).encode("cp1252")

        fixtures = {
            ProviderId.VIENNA: vienna,
            ProviderId.IZMIR: izmir,
            ProviderId.BARCELONA: json.dumps(
                [barcelona],
                ensure_ascii=False,
            ).encode("utf-8"),
        }

        inputs = tuple(
            CityExecutionInput(
                request=ProviderRequest(
                    provider_id=provider,
                    requested_date=(
                        None
                        if provider is ProviderId.VIENNA
                        else day
                    ),
                    retrieved_at=now,
                    now=now,
                ),
                payload=payload,
            )
            for provider, payload in fixtures.items()
        )

        return run_multi_city_agent(
            self.manager,
            inputs,
            now=now,
            **POLICY,
        )

    def close(self):
        self._directory.cleanup()
