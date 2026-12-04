"""Offline security tests for Azure billing evidence."""

import importlib.util
from pathlib import Path
from datetime import datetime, timezone

import pytest


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "cloud_billing_evidence.py"
)

NOW = datetime(
    2026, 12, 4, 12, 0,
    tzinfo=timezone.utc
)


@pytest.fixture
def billing():
    spec = importlib.util.spec_from_file_location(
        "cloud_billing_evidence", SCRIPT
    )

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


def record(**overrides):
    data = {
        "date": "2026-12-04T00:00:00Z",
        "billingCurrencyCode": "EUR",
        "costInBillingCurrency": 0,
        "quantity": 0.48233,
        "effectivePrice": 0,
        "consumedService": "Microsoft.ContainerRegistry",
        "meterName": "Standard Registry Unit - Free",
        "unitOfMeasure": "1/Day",
        "resourceGroup": "rg-citymind-dev",
        "chargeType": "Usage",
    }

    data.update(overrides)

    return {"properties": data}


def response(*records):
    return {
        "nextLink": None,
        "value": list(records),
    }


def test_valid_billing_evidence(billing):
    report = billing.validate_billing(
        response(record()), NOW
    )

    assert report["status"] == "PASS"
    assert report["reported_cost_eur"] == 0
    assert report["acr_unit_days"] == 0.48233

    assert report["billing_complete"] is False
    assert report["entitlement_verified"] is False
    assert report["demo_allowed"] is False


@pytest.mark.parametrize(
    "cost", [0.01, 1, 10, -1]
)
def test_nonzero_cost_blocked(billing, cost):
    report = billing.validate_billing(
        response(record(costInBillingCurrency=cost)),
        NOW,
    )

    assert report["status"] == "BLOCK"


def test_positive_cost_not_hidden_by_refund(billing):
    report = billing.validate_billing(
        response(
            record(costInBillingCurrency=1),
            record(costInBillingCurrency=-1),
        ),
        NOW,
    )

    assert report["reported_cost_eur"] == 0
    assert report["positive_cost_records"] == 1
    assert report["status"] == "BLOCK"


def test_paid_effective_price_blocked(billing):
    report = billing.validate_billing(
        response(record(effectivePrice=0.01)),
        NOW,
    )

    assert report["status"] == "BLOCK"


def test_wrong_currency_rejected(billing):
    with pytest.raises(ValueError):
        billing.validate_billing(
            response(record(billingCurrencyCode="USD")),
            NOW,
        )


@pytest.mark.parametrize(
    "invalid",
    [None, True, "1", float("nan"), float("inf")],
)
def test_invalid_cost_rejected(billing, invalid):
    with pytest.raises(ValueError):
        billing.validate_billing(
            response(record(costInBillingCurrency=invalid)),
            NOW,
        )


def test_negative_quantity_rejected(billing):
    with pytest.raises(ValueError):
        billing.validate_billing(
            response(record(quantity=-1)),
            NOW,
        )


def test_unknown_meter_blocked(billing):
    report = billing.validate_billing(
        response(
            record(),
            record(meterName="Unexpected Meter"),
        ),
        NOW,
    )

    assert report["status"] == "BLOCK"
    assert report["unexpected_meters"] == 1


def test_missing_acr_evidence_rejected(billing):
    with pytest.raises(ValueError):
        billing.validate_billing(
            response(record(meterName="Paid Registry")),
            NOW,
        )


def test_incomplete_pagination_rejected(billing):
    data = response(record())
    data["nextLink"] = "https://example.invalid/next"

    with pytest.raises(ValueError):
        billing.validate_billing(data, NOW)


def test_empty_records_rejected(billing):
    with pytest.raises(ValueError):
        billing.validate_billing(response(), NOW)


def test_future_usage_rejected(billing):
    with pytest.raises(ValueError):
        billing.validate_billing(
            response(
                record(date="2026-12-05T00:00:00Z")
            ),
            NOW,
        )


def test_stale_evidence_blocked(billing):
    report = billing.validate_billing(
        response(
            record(date="2026-12-01T00:00:00Z")
        ),
        NOW,
    )

    assert report["status"] == "BLOCK"


@pytest.mark.parametrize(
    "quantity,expected",
    [
        (15.49, "PASS"),
        (15.5, "WARNING"),
        (23.24, "WARNING"),
        (23.25, "BLOCK"),
        (31, "BLOCK"),
    ],
)
def test_acr_quota_thresholds(
    billing, quantity, expected
):
    report = billing.validate_billing(
        response(record(quantity=quantity)),
        NOW,
    )

    assert report["status"] == expected
    assert report["demo_allowed"] is False


def test_previous_month_excluded(billing):
    report = billing.validate_billing(
        response(
            record(),
            record(
                date="2026-11-30T00:00:00Z",
                costInBillingCurrency=10,
            ),
        ),
        NOW,
    )

    assert report["records"] == 1
    assert report["reported_cost_eur"] == 0


def test_search_free_usage(billing):
    search = record(
        consumedService="Microsoft.Search",
        meterName="Free Unit",
        unitOfMeasure="1 Hour",
        resourceGroup="rg-aviation-copilot",
        quantity=24,
    )

    report = billing.validate_billing(
        response(record(), search),
        NOW,
    )

    assert report["status"] == "PASS"
    assert report["search_free_hours"] == 24


def test_unexpected_charge_type_blocked(billing):
    report = billing.validate_billing(
        response(
            record(),
            record(chargeType="Purchase"),
        ),
        NOW,
    )

    assert report["status"] == "BLOCK"
