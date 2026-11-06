"""Tasks and trials monitoring view for Streamlit application."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_page_header
from frontend.views.tasks_active import render_active_tasks_tab
from frontend.views.tasks_history_curves import (
    render_tasks_curves_tab,
    render_tasks_history_tab,
)
from frontend.views.tasks_queues import render_tasks_queues_tab
from frontend.views.tasks_quick import render_quick_launcher
from frontend.views.tasks_sweeps_dlq import (
    render_dlq_tab,
    render_optuna_sweeps_tab,
)


def render_tasks(api_client: ClusterApiClient, token: str) -> None:
    """Renders Celery queues, active training trials with epoch telemetry and live logs, historical studies, and Optuna metrics.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Tasks, Queues & Sweep Telemetry",
        subtitle="Live Celery queue backlog, Optuna hyperparameter sweeps, real-time training progress, and DLQ quarantine.",
        badge_text="Workload Monitor",
    )

    current_user = st.session_state.get("username", "wisrovi")

    render_quick_launcher(api_client, token)

    tab_queues, tab_active, tab_sweeps, tab_dlq, tab_history, tab_metrics = st.tabs([
        "📋 Celery Queues & Waitlist",
        "⚡ Active Tasks & Live Logs",
        "🗃️ Optuna Sweeps & Studies",
        "🧯 DLQ Quarantine Queue",
        "📜 Study History & Diagnostics",
        "📈 Optuna Curves & Metrics",
    ])

    with tab_queues:
        render_tasks_queues_tab(api_client, token)

    with tab_active:
        render_active_tasks_tab(api_client, token)

    with tab_sweeps:
        render_optuna_sweeps_tab(api_client, token)

    with tab_dlq:
        render_dlq_tab(api_client, token)

    with tab_history:
        render_tasks_history_tab(current_user, api_client, token)

    with tab_metrics:
        render_tasks_curves_tab(api_client, token)
