"""Invoker distribution rendering component for cluster overview.

Provides tabular and rack grid representations of invoker nodes.
"""

from typing import Any, Dict, List
import streamlit as st


def render_invoker_table(invokers: List[Dict[str, Any]]) -> None:
    """Renders invokers in tabular summary layout.

    Args:
        invokers: List of invoker status dictionaries.

    Returns:
        None.
    """
    table_data = []
    for inv in invokers:
        ip = inv.get("worker_ip", "unknown")
        hostname = inv.get("hostname", "unknown")
        gpu_info = f"{inv.get('physical', {}).get('gpu_model', 'N/A')} ({inv.get('physical', {}).get('gpu_count', 0)})"
        vram_info = inv.get("physical", {}).get("gpu_memory_total", "N/A")
        max_gpu = f"{inv.get('limits', {}).get('max_gpu_percent', 30)}%"
        max_ram = inv.get("limits", {}).get("max_ram", "N/A")
        max_cpu = f"{inv.get('limits', {}).get('max_cpu_cores', 'N/A')} cores"
        state = inv.get("pause_state", "active")
        badge = "🟢 Active" if state == "active" else f"⏸️ {state}"

        table_data.append({
            "Worker IP": ip,
            "Hostname": hostname,
            "GPU Model": gpu_info,
            "Total VRAM": vram_info,
            "Allocated MAX_GPU": max_gpu,
            "Allocated RAM": max_ram,
            "Allocated CPU": max_cpu,
            "Queue Status": badge,
        })
    st.dataframe(table_data, use_container_width=True, hide_index=True)


def render_invoker_rack_grid(invokers: List[Dict[str, Any]]) -> None:
    """Renders invokers in visual server rack grid layout.

    Args:
        invokers: List of invoker status dictionaries.

    Returns:
        None.
    """
    st.caption("Visual cluster topology with allocated load:")
    cols = st.columns(3)
    for idx, inv in enumerate(invokers):
        with cols[idx % 3]:
            ip = inv.get("worker_ip", "unknown")
            hostname = inv.get("hostname", "unknown")
            state = inv.get("pause_state", "active")
            gpu_model = inv.get("physical", {}).get("gpu_model", "GPU")
            vram_total = inv.get("physical", {}).get("gpu_memory_total", "N/A")
            max_gpu_pct = float(inv.get("limits", {}).get("max_gpu_percent", 30))
            max_ram = inv.get("limits", {}).get("max_ram", "16g")
            max_cpu = inv.get("limits", {}).get("max_cpu_cores", 4.0)

            state_color = "#10B981" if state == "active" else ("#F59E0B" if "pause" in state else "#3B82F6")
            pulse_cls = "pulse-green" if state == "active" else ("pulse-amber" if "pause" in state else "pulse-blue")

            with st.container(border=True):
                st.markdown(
                    f"""
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                        <div style="display: flex; align-items: center; gap: 6px;">
                            <span class="pulse-dot {pulse_cls}"></span>
                            <span style="font-weight: 700; color: #FFFFFF; font-size: 1.05rem;">{hostname}</span>
                        </div>
                        <span style="background: rgba(255,255,255,0.06); color: {state_color}; border: 1px solid rgba(255,255,255,0.1); font-size: 0.7rem; font-weight: 700; padding: 2px 6px; border-radius: 4px; text-transform: uppercase;">
                            {state}
                        </span>
                    </div>
                    <div style="font-family: 'JetBrains Mono', monospace; font-size: 0.8rem; color: #94A3B8; margin-bottom: 8px;">
                        {ip} &nbsp;•&nbsp; <span style="color: #60A5FA;">{gpu_model}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.write(f"• **Physical VRAM:** `{vram_total}`")
                st.progress(min(max_gpu_pct / 100.0, 1.0), text=f"Max VRAM Limit: {int(max_gpu_pct)}%")
                st.markdown(
                    f"""
                    <div style="display: flex; gap: 6px; margin-top: 8px;">
                        <span style="background: rgba(15, 23, 42, 0.7); border: 1px solid rgba(255,255,255,0.06); padding: 3px 8px; border-radius: 6px; font-size: 0.75rem; color: #E2E8F0; font-family: monospace;">RAM: {max_ram}</span>
                        <span style="background: rgba(15, 23, 42, 0.7); border: 1px solid rgba(255,255,255,0.06); padding: 3px 8px; border-radius: 6px; font-size: 0.75rem; color: #E2E8F0; font-family: monospace;">CPU: {max_cpu} cores</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_invoker_distribution(data: Dict[str, Any]) -> None:
    """Renders invoker distribution section with view mode selection.

    Args:
        data: Overview telemetry dictionary.

    Returns:
        None.
    """
    col_v1, col_v2 = st.columns([2, 1])
    with col_v1:
        st.subheader("🖥️ Invoker Node Distribution")
    with col_v2:
        view_mode = st.radio(
            "View mode:",
            options=["📋 Summary Table", "🗺️ Server Rack Grid"],
            horizontal=True,
            label_visibility="collapsed",
            key="overview_view_mode",
        )

    invokers = data.get("invokers", [])
    if not invokers:
        st.info("No registered invokers have been detected in Redis yet.")
        return

    if view_mode == "📋 Summary Table":
        render_invoker_table(invokers)
    else:
        render_invoker_rack_grid(invokers)
