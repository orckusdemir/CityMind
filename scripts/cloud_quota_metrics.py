"""Strict Azure monthly platform metric verification."""

import math
from datetime import datetime, timedelta, timezone


APPLICATIONS = (
    ("rg-citymind-dev", "ca-citymind-api-v2", 0.5, 1.0),
    ("rg-citymind-dev", "ca-citymind-dashboard-v2", 0.25, 0.5),
    ("rg-copilot", "copilot-api", 0.5, 1.0),
)

CPU_QUOTA = 180_000
MEMORY_QUOTA = 360_000
REQUEST_QUOTA = 2_000_000


def utc_string(value):
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_timestamp(value):
    result = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if result.utcoffset() != timedelta(0):
        raise ValueError("UTC timestamp required")

    return result


def month_window():
    end = datetime.now(timezone.utc).replace(
        second=0, microsecond=0
    )

    start = end.replace(
        day=1, hour=0, minute=0
    )

    if end <= start:
        raise ValueError("Empty monthly metric window")

    return start, end


def validate_series(
    response, metric, start, end,
    interval, aggregation
):
    if response["interval"] != interval:
        raise ValueError("Unexpected metric interval")

    bounds = response["timespan"].split("/")

    if len(bounds) != 2:
        raise ValueError("Invalid timespan")

    if (
        parse_timestamp(bounds[0]) != start
        or parse_timestamp(bounds[1]) != end
    ):
        raise ValueError("Incomplete metric timespan")

    metrics = response["value"]

    if len(metrics) != 1:
        raise ValueError("Unexpected metric count")

    item = metrics[0]

    if item["name"]["value"] != metric:
        raise ValueError("Unexpected metric name")

    if item.get("errorCode", "Success") != "Success":
        raise ValueError("Azure metric error")

    series = item["timeseries"]

    if len(series) != 1:
        raise ValueError("Unexpected time series count")

    step = timedelta(
        minutes=1 if interval == "PT1M" else 60
    )

    expected = math.ceil((end - start) / step)

    points = series[0]["data"]

    if len(points) != expected:
        raise ValueError("Incomplete metric coverage")

    total = 0.0

    for index, point in enumerate(points):
        timestamp = parse_timestamp(
            point["timeStamp"]
        )

        if timestamp != start + index * step:
            raise ValueError("Metric timestamp gap")

        value = point.get(aggregation)

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or value < 0
        ):
            raise ValueError("Missing or invalid metric")

        total += value

    return total


def collect_monthly_usage(query):
    start, end = month_window()

    applications = []

    cpu_seconds = 0.0
    memory_seconds = 0.0
    requests = 0.0

    for group, name, cpu, memory in APPLICATIONS:
        resource_id = query(
            "containerapp", "show",
            "--name", name,
            "--resource-group", group,
            "--query", "id",
        )

        common = (
            "--resource", resource_id,
            "--start-time", utc_string(start),
            "--end-time", utc_string(end),
        )

        replicas = query(
            "monitor", "metrics", "list",
            *common,
            "--metric", "Replicas",
            "--interval", "PT1M",
            "--aggregation", "Maximum",
        )

        replica_minutes = validate_series(
            replicas, "Replicas", start, end,
            "PT1M", "maximum"
        )

        request_data = query(
            "monitor", "metrics", "list",
            *common,
            "--metric", "Requests",
            "--interval", "PT1H",
            "--aggregation", "Total",
        )

        request_count = validate_series(
            request_data, "Requests", start, end,
            "PT1H", "total"
        )

        app_cpu = replica_minutes * 60 * cpu
        app_memory = replica_minutes * 60 * memory

        cpu_seconds += app_cpu
        memory_seconds += app_memory
        requests += request_count

        applications.append({
            "application": name,
            "replica_minutes": replica_minutes,
            "estimated_cpu_seconds": app_cpu,
            "estimated_memory_seconds": app_memory,
            "platform_requests": request_count,
        })

    return {
        "start": utc_string(start),
        "end": utc_string(end),
        "billing_verified": False,
        "applications": applications,
        "cpu_seconds": cpu_seconds,
        "memory_seconds": memory_seconds,
        "requests": requests,
        "cpu_percent": round(
            cpu_seconds / CPU_QUOTA * 100, 6
        ),
        "memory_percent": round(
            memory_seconds / MEMORY_QUOTA * 100, 6
        ),
        "request_percent": round(
            requests / REQUEST_QUOTA * 100, 6
        ),
    }
