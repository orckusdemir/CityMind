"""Read-only Azure reported billing evidence validation."""

import math
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID


ACR_MONTHLY_LIMIT = Decimal("31")

WARNING_RATIO = Decimal("0.50")
BLOCK_RATIO = Decimal("0.75")


def number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise ValueError("Invalid billing numeric value")

    return Decimal(str(value))


def validate_billing(response, now=None):
    now = now or datetime.now(timezone.utc)

    month_start = now.date().replace(day=1)

    if response.get("nextLink"):
        raise ValueError("Incomplete billing pagination")

    records = response["value"]

    if not isinstance(records, list) or not records:
        raise ValueError("No billing evidence available")

    total_cost = Decimal("0")
    acr_quantity = Decimal("0")

    positive_cost_records = 0
    nonzero_price_records = 0
    acr_records = 0
    search_hours = Decimal("0")

    current_records = 0
    latest_date = None
    unexpected_meters = 0

    for record in records:
        data = record["properties"]

        usage_date = datetime.fromisoformat(
            data["date"].replace("Z", "+00:00")
        ).date()

        if usage_date > now.date():
            raise ValueError("Future billing date")

        if usage_date < month_start:
            continue

        current_records += 1

        if latest_date is None or usage_date > latest_date:
            latest_date = usage_date

        if data["billingCurrencyCode"] != "EUR":
            raise ValueError("Unexpected billing currency")

        cost = number(data["costInBillingCurrency"])
        quantity = number(data["quantity"])
        price = number(data["effectivePrice"])

        if quantity < 0:
            raise ValueError("Negative usage quantity")

        total_cost += cost

        if cost > 0:
            positive_cost_records += 1

        if price != 0:
            nonzero_price_records += 1

        service = data["consumedService"]
        meter = data["meterName"]
        unit = data["unitOfMeasure"]
        group = data["resourceGroup"]

        if data["chargeType"] != "Usage":
            unexpected_meters += 1
            continue

        if (
            service == "Microsoft.ContainerRegistry"
            and meter == "Standard Registry Unit - Free"
            and unit == "1/Day"
            and group == "rg-citymind-dev"
        ):
            acr_records += 1
            acr_quantity += quantity

        elif (
            service == "Microsoft.Search"
            and meter == "Free Unit"
            and unit == "1 Hour"
            and group == "rg-aviation-copilot"
        ):
            search_hours += quantity

        else:
            unexpected_meters += 1

    if current_records == 0:
        raise ValueError("Current month evidence unavailable")

    if acr_records == 0:
        raise ValueError("ACR free meter evidence unavailable")

    ratio = acr_quantity / ACR_MONTHLY_LIMIT

    evidence_age_days = (
        now.date() - latest_date
    ).days

    reasons = []

    if total_cost != 0 or positive_cost_records:
        reasons.append("Nonzero reported cost")

    if nonzero_price_records:
        reasons.append("Nonzero effective price")

    if unexpected_meters:
        reasons.append("Unexpected billing meter")

    if evidence_age_days > 2:
        reasons.append("Reported billing evidence too old")

    if ratio >= BLOCK_RATIO:
        reasons.append("ACR quota safety threshold reached")

    if reasons:
        status = "BLOCK"
    elif ratio >= WARNING_RATIO:
        status = "WARNING"
    else:
        status = "PASS"

    return {
        "status": status,
        "source": "Azure Consumption Usage Details",
        "month": month_start.strftime("%Y-%m"),
        "records": current_records,
        "currency": "EUR",
        "reported_cost_eur": float(total_cost),
        "positive_cost_records": positive_cost_records,
        "nonzero_price_records": nonzero_price_records,
        "unexpected_meters": unexpected_meters,
        "acr_free_records": acr_records,
        "acr_unit_days": float(acr_quantity),
        "acr_monthly_limit": float(ACR_MONTHLY_LIMIT),
        "acr_percent": round(float(ratio * 100), 6),
        "search_free_hours": float(search_hours),
        "latest_usage_date": latest_date.isoformat(),
        "evidence_age_days": evidence_age_days,
        "billing_complete": False,
        "entitlement_verified": False,
        "demo_allowed": False,
        "reasons": reasons,
    }


def collect_billing_evidence(query, subscription):
    subscription = str(UUID(subscription))

    response = query(
        "rest", "--method", "get",
        "--url",
        "https://management.azure.com"
        f"/subscriptions/{subscription}"
        "/providers/Microsoft.Consumption/usageDetails"
        "?api-version=2023-05-01",
        "--query",
        "{nextLink:nextLink,value:value[]."
        "{properties:{"
        "date:properties.date,"
        "billingCurrencyCode:properties.billingCurrencyCode,"
        "costInBillingCurrency:properties.costInBillingCurrency,"
        "quantity:properties.quantity,"
        "effectivePrice:properties.effectivePrice,"
        "consumedService:properties.consumedService,"
        "meterName:properties.meterName,"
        "unitOfMeasure:properties.unitOfMeasure,"
        "resourceGroup:properties.resourceGroup,"
        "chargeType:properties.chargeType"
        "}}}",
    )

    return validate_billing(response)
