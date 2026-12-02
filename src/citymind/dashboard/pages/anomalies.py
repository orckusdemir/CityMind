"""Detected anomaly visualization."""

import streamlit as st

from citymind.dashboard.api_client import DashboardAPIError


def render(client):

    st.title("Anomaly Monitoring")

    st.caption(
        "Deterministic PM2.5 anomaly classification"
    )

    try:
        result = client.anomalies()

    except DashboardAPIError as exc:
        st.error(str(exc))
        return

    records = result.get("anomalies", [])

    high = sum(
        item.get("analysis", {}).get("severity") == "high"
        for item in records
    )

    review = sum(
        item.get("analysis", {}).get("severity") == "review"
        for item in records
    )

    columns = st.columns(3)

    columns[0].metric("Total anomalies", len(records))
    columns[1].metric("High severity", high)
    columns[2].metric("Requires review", review)

    severity = st.selectbox(
        "Severity filter",
        ["All", "high", "review"],
    )

    if not records:
        st.info("No anomalies in the available cache.")
        return

    for item in records:

        analysis = item.get("analysis", {})
        measurement = item.get("measurement", {})

        level = analysis.get("severity", "unknown")

        if severity != "All" and severity != level:
            continue

        with st.expander(
            f"{level.upper()} | "
            f"{measurement.get('value', 'N/A')} µg/m³ | "
            f"{measurement.get('measured_at', 'Unknown')}"
        ):

            st.write(
                "Data status:",
                analysis.get("data_status", "unknown"),
            )

            st.write(
                "Classification reason:",
                analysis.get("reason", "Unavailable"),
            )

            st.write(
                "Live alert created:",
                "No",
            )

            st.json(analysis)

    st.caption(
        "CITYMIND prototype thresholds are not "
        "official regulatory AQI classifications."
    )
