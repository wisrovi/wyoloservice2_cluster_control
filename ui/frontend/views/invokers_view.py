"""Invokers management view with interactive resource sliders, filters, presets, and pause controls."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_page_header
from frontend.views.invokers_card import (
    render_k8s_conditions,
    render_node_maintenance_section,
    render_nvml_telemetry,
    render_pause_and_drain_controls,
)
from frontend.views.invokers_resources import (
    render_gpu_process_monitor,
    render_resource_sliders,
)
from frontend.views.invokers_toolbar import (
    render_batch_actions,
    render_filter_toolbar,
    render_image_sync_section,
)


def render_invokers(api_client: ClusterApiClient, token: str) -> None:
    """Renders the invokers management view with multi-field filters, presets and controls.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Invoker Nodes & Resource Allocation",
        subtitle="Fine-tune compute profiles (VRAM, RAM, CPU), inspect live NVML thermals, and orchestrate queues.",
        badge_text="Compute Fabric",
    )

    try:
        invokers = api_client.list_invokers(token)
    except Exception as e:
        st.error(f"Failed to load invokers: {e}")
        return

    if not invokers:
        st.warning("No registered invoker nodes were found.")
        return

    filtered = render_filter_toolbar(invokers)
    render_batch_actions(filtered, len(invokers), api_client, token)
    render_image_sync_section(api_client, token)

    st.divider()

    for idx, inv in enumerate(filtered):
        worker_ip = inv.get("worker_ip", "unknown")
        hostname = inv.get("hostname", "unknown")
        physical = inv.get("physical", {})
        pause_state = inv.get("pause_state", "active")

        status_icon = "🟢" if pause_state == "active" else ("🟡" if "paused" in pause_state else "🛡️")
        runtime_badge = "☸️ K8s" if "Kubernetes" in inv.get("orchestration_runtime", "") else "🐳 Docker"
        pause_suffix = f" [⏰ Until {inv.get('pause_until')}]" if inv.get("pause_until") and "paused" in pause_state else ""
        expander_title = f"{status_icon} {hostname} ({worker_ip}) [{runtime_badge}] — {physical.get('gpu_model', 'N/A')}{pause_suffix}"

        with st.expander(expander_title, expanded=(len(filtered) == 1 or idx == 0)):
            col_info, col_controls = st.columns([1, 1], gap="medium")

            with col_info:
                st.markdown("#### 🖥️ Detected Physical Hardware")
                st.write(f"• **GPU Model:** `{physical.get('gpu_model', 'N/A')}`")
                st.write(f"• **GPU Count:** `{physical.get('gpu_count', 0)}`")
                st.write(f"• **Total VRAM:** `{physical.get('gpu_memory_total', 'N/A')}`")
                st.write(f"• **Total RAM:** `{physical.get('ram_total', 'N/A')}`")
                st.write(f"• **Physical CPU Cores:** `{physical.get('cpu_cores', 'N/A')}`")
                st.write(f"• **Orchestration Runtime:** `{inv.get('orchestration_runtime', 'Docker Standalone')}`")
                st.caption(f"Last sync: {inv.get('updated_at', 'N/A')}")

                render_nvml_telemetry(physical)
                render_k8s_conditions(inv)
                render_pause_and_drain_controls(inv, api_client, token)
                render_node_maintenance_section(worker_ip, api_client, token)

            with col_controls:
                render_resource_sliders(inv, api_client, token)

            render_gpu_process_monitor(worker_ip, api_client, token)
