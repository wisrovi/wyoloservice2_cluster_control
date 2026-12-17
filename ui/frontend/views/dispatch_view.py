"""Task Dispatcher and Active Training monitor view for NeuralForge Cluster Control."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_page_header
from frontend.views.dispatch_active import render_active_workloads
from frontend.views.dispatch_launcher import render_smart_launcher
from frontend.views.dispatch_queues import render_celery_queues_section


def render_dispatch(api_client: ClusterApiClient, token: str) -> None:
    """Renders smart task dispatcher, duration estimator, and active training progress.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Smart Dispatch & Training Launcher",
        subtitle="Orchestrate training runs with AI node matching, pre-flight dataset verification, and live ETA estimation.",
        badge_text="Scheduler Studio",
    )

    render_smart_launcher(api_client, token)

    st.markdown("---")
    render_active_workloads(api_client, token)

    st.markdown("---")
    render_celery_queues_section(api_client, token)
