"""CITYMIND intelligence workspace."""

import streamlit as st

from citymind.dashboard.auth import is_authorized

from citymind.dashboard.config import load_dashboard_config

from citymind.dashboard.api_client import (
    CityMindAPIClient,
    DashboardAPIError,
)

from citymind.dashboard.views import (
    overview,
    air_quality,
    anomalies,
    incidents,
    investigations,
    observability,
    multi_city,
)

from citymind.dashboard.ui import (
    apply_theme,
    brand,
    footer,
)

st.set_page_config(
    page_title="CITYMIND | Urban Intelligence",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

if not is_authorized(st.context.headers):
    st.error("Access denied.")
    st.stop()

apply_theme()

try:
    config = load_dashboard_config()

except ValueError:
    st.error("Workspace configuration is unavailable.")
    st.stop()

client = CityMindAPIClient(config)

with st.sidebar:

    brand()

    try:
        client.health()
        st.success("Backend connected")

    except DashboardAPIError:
        st.error("Backend unavailable")
        st.stop()

    st.caption("WORKSPACE")

    if "workspace_page" not in st.session_state:
        st.session_state.workspace_page = "Overview"

    navigation = {
        "Overview": "▦  Overview",
        "Air Quality": "◉  Air Quality",
        "Anomalies": "◇  Anomalies",
        "Incidents": "▤  Incidents",
        "Investigations": "◎  Investigations",
        "Observability": "◈  Observability",
        "Multi-City": "◎  Multi-City",
    }

    for name, label in navigation.items():

        if st.button(
            label,
            key=f"nav_{name}",
            type=(
                "primary"
                if st.session_state.workspace_page == name
                else "secondary"
            ),
            width="stretch",
        ):
            st.session_state.workspace_page = name
            st.rerun()

    page = st.session_state.workspace_page

    st.divider()

    st.caption("MONITORING REGION")
    st.markdown("**İzmir, Türkiye**")
    st.caption("Read-only workspace")

    st.button(
        "↻ Refresh data",
        width="stretch",
    )

    st.caption("CITYMIND · Development Preview")


pages = {
    "Overview": overview.render,
    "Air Quality": air_quality.render,
    "Anomalies": anomalies.render,
    "Incidents": incidents.render,
    "Investigations": investigations.render,
    "Observability": observability.render,
    "Multi-City": multi_city.render,
}

pages[page](client)

footer()
