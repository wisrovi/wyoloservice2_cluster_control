"""Cluster overview view for Streamlit application."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_cluster_pulse_bar, render_page_header
from frontend.views.overview_grid import render_invoker_distribution
from frontend.views.overview_helpers import (
    render_overview_health,
    render_overview_kpis,
    render_smoke_and_k8s_controls,
    render_workload_and_green_ai,
)


def render_overview(api_client: ClusterApiClient, token: str) -> None:
    """Renders the executive cluster overview dashboard, watchdog, and workload trends.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Operations Center & Topology",
        subtitle="Real-time cluster telemetry, compute fabrics, node health watchdog, and workload distribution.",
        badge_text="Executive Dashboard",
    )

    try:
        data = api_client.get_overview(token)
    except Exception as e:
        st.error(f"Failed to load cluster overview: {e}")
        return

    try:
        health = api_client.get_cluster_health(token)
    except Exception:
        health = None

    render_cluster_pulse_bar(data, health)
    render_overview_kpis(data)

    st.divider()

    if health:
        render_overview_health(health)

    render_smoke_and_k8s_controls(api_client, token)

    st.divider()

    render_workload_and_green_ai(api_client, token)

    st.divider()

    render_invoker_distribution(data)
