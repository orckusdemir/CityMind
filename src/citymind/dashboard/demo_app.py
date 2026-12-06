"""Explicit local-only synthetic administration demo."""

import os

import streamlit as st

from citymind.dashboard.ui import (
    apply_theme,
    brand,
    footer,
)
from citymind.dashboard.views.multi_city import (
    render_demo,
)


st.set_page_config(
    page_title="CITYMIND | Offline Demo",
    page_icon="🌐",
    layout="wide",
)

if (
    os.getenv("CITYMIND_OFFLINE_DEMO") != "1"
    or os.getenv("CITYMIND_DASHBOARD_AUTH_MODE") != "local"
    or st.get_option("server.address") not in {
        "127.0.0.1", "::1", "localhost"
    }
):
    st.error("Offline demonstration is disabled.")
    st.stop()

apply_theme()

with st.sidebar:
    brand()
    st.caption("SYNTHETIC OFFLINE DEMO")
    st.caption("No operational access")

render_demo()
footer()
