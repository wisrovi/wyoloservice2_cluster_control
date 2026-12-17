"""Study History, Optuna Analytics, and Report Exporter view for NeuralForge Cluster Control."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_page_header
from frontend.views.history_analytics import (
    render_compare_tab,
    render_curves_tab,
    render_export_tab,
)
from frontend.views.history_table import render_history_tab


def render_history(api_client: ClusterApiClient, token: str) -> None:
    """Renders historical study browser, Optuna trial curves, and report export.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Training History & Analytics Explorer",
        subtitle="Filter historical training runs, visualize Optuna convergence curves, compare experiments head-to-head, and export reports.",
        badge_text="Analytics Studio",
    )

    current_user = st.session_state.get("username", "wisrovi")

    tab_history, tab_metrics, tab_compare, tab_export = st.tabs([
        "📜 History & Search",
        "📈 Learning Curves (Optuna)",
        "🔬 Head-to-Head Comparison",
        "📥 Report Exporter",
    ])

    try:
        raw_history = api_client.list_task_history(token, limit=100)
    except Exception as he:
        st.error(f"Failed to load study history: {he}")
        raw_history = []

    with tab_history:
        render_history_tab(raw_history, current_user, api_client, token)

    with tab_metrics:
        render_curves_tab(raw_history, api_client, token)

    with tab_compare:
        render_compare_tab(raw_history, api_client, token)

    with tab_export:
        render_export_tab(raw_history, api_client, token)
