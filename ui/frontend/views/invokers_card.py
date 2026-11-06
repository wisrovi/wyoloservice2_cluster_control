"""Hardware telemetry, pause/drain controls, and remote maintenance for invoker cards."""

from typing import Any, Dict
import streamlit as st


def render_nvml_telemetry(physical: Dict[str, Any]) -> None:
    """Renders live NVML GPU thermals and utilization metrics.

    Args:
        physical: Hardware physical specs dictionary.

    Returns:
        None.
    """
    temp_c = physical.get("gpu_temp_c")
    power_w = physical.get("gpu_power_watts")
    tdp_w = physical.get("gpu_tdp_watts")
    util_pct = physical.get("gpu_compute_util_pct")

    if temp_c is not None or power_w is not None or util_pct is not None:
        st.markdown("##### 🌡️ NVML Live Telemetry")
        col_nv1, col_nv2, col_nv3 = st.columns(3)
        with col_nv1:
            t_val = temp_c if temp_c is not None else 0.0
            t_color = "🟢" if t_val < 70 else ("🟡" if t_val < 80 else "🔴")
            st.metric("Temperature", f"{t_val:.1f} °C", delta=f"{t_color} Normal" if t_val < 75 else f"{t_color} Hot", delta_color="off")
        with col_nv2:
            p_val = power_w if power_w is not None else 0.0
            tdp_val = tdp_w if tdp_w is not None else 250.0
            st.metric("Power (Watts)", f"{p_val:.0f} W / {tdp_val:.0f} W", help="Consumption vs TDP Limit")
        with col_nv3:
            u_val = util_pct if util_pct is not None else 0.0
            st.metric("GPU Compute", f"{u_val:.0f}%", help="CUDA Core Utilization")


def render_k8s_conditions(inv: Dict[str, Any]) -> None:
    """Renders Kubernetes node status, pressure conditions, and GPU plugin capacity.

    Args:
        inv: Invoker node dictionary.

    Returns:
        None.
    """
    k8s_cond = inv.get("k8s_conditions") or {}
    k8s_gpu = inv.get("k8s_gpu_plugin") or {}
    if k8s_cond or k8s_gpu:
        st.markdown("##### ☸️ Kubernetes Node Status")
        col_k1, col_k2, col_k3 = st.columns(3)
        with col_k1:
            k_ready = k8s_cond.get("ready", True)
            st.write(f"• **K8s Node:** {'🟢 Ready' if k_ready else '🔴 NotReady'}")
        with col_k2:
            d_press = k8s_cond.get("disk_pressure", False)
            m_press = k8s_cond.get("memory_pressure", False)
            press_str = "🟢 Normal" if (not d_press and not m_press) else ("⚠️ DiskPressure" if d_press else "⚠️ MemPressure")
            st.write(f"• **Pressure:** `{press_str}`")
        with col_k3:
            g_alloc = k8s_gpu.get("allocatable", 1)
            g_cap = k8s_gpu.get("capacity", 1)
            st.write(f"• **GPU Plugin:** `{g_alloc}/{g_cap} Allocatable`")


def render_pause_and_drain_controls(inv: Dict[str, Any], api_client: Any, token: str) -> None:
    """Renders pause, drain, resume, and diagnosis buttons for invoker node.

    Args:
        inv: Invoker node dictionary.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    worker_ip = inv.get("worker_ip", "unknown")
    pause_state = inv.get("pause_state", "active")

    st.markdown("##### ⏯️ Public Queue Status & Control")
    if pause_state == "active":
        st.success("🟢 **PUBLIC QUEUE ACTIVE** — Consuming global and private tasks.")
    elif "paused" in pause_state and inv.get("pause_until"):
        st.warning(f"🟡 **TEMPORARILY PAUSED** — Until `{inv.get('pause_until')}`. Serving private queue only.")
    elif pause_state == "draining":
        st.info("🛡️ **DRAINING** — Waiting for the active task to finish before pausing.")
    else:
        st.error("🔴 **PAUSED INDEFINITELY** — Public queue disabled. Serving private queue only.")

    col_p1, col_p2, col_p3, col_p4, col_p5 = st.columns(5)
    with col_p1:
        if st.button("▶️ Resume", key=f"btn_res_{worker_ip}", use_container_width=True):
            try:
                api_client.set_pause(token, worker_ip, action="resume")
                st.success(f"Node {worker_ip} resumed.")
                st.rerun()
            except Exception as pe:
                st.error(f"Error: {pe}")
    with col_p2:
        if st.button("⏸️ 4h", key=f"btn_p4_{worker_ip}", use_container_width=True):
            try:
                api_client.set_pause(token, worker_ip, action="pause", mode="temporal", hours=4.0)
                st.success(f"Node {worker_ip} paused for 4 hours.")
                st.rerun()
            except Exception as pe:
                st.error(f"Error: {pe}")
    with col_p3:
        if st.button("⏹️ Indef.", key=f"btn_pind_{worker_ip}", use_container_width=True):
            try:
                api_client.set_pause(token, worker_ip, action="pause", mode="perpetual")
                st.warning(f"Node {worker_ip} paused indefinitely.")
                st.rerun()
            except Exception as pe:
                st.error(f"Error: {pe}")
    with col_p4:
        if st.button("🛡️ Drain", key=f"btn_drain_{worker_ip}", use_container_width=True, help="Halts queue and evicts active workloads"):
            try:
                api_client.drain_invoker(token, worker_ip, reason="Manual graceful drain & evict", evict=True)
                st.info(f"Node {worker_ip} is draining; active workloads are evicted.")
                st.rerun()
            except Exception as de:
                st.error(f"Failed to drain node: {de}")
    with col_p5:
        if st.button("🔍 Diagnose", key=f"btn_diag_{worker_ip}", use_container_width=True, help="SSH socket and Celery check"):
            try:
                diag = api_client.diagnose_invoker(token, worker_ip)
                st.session_state[f"diag_res_{worker_ip}"] = diag
                st.rerun()
            except Exception as dge:
                st.error(f"Diagnostics failed: {dge}")

    col_u_in, col_u_btn = st.columns([3, 2])
    with col_u_in:
        u_time_val = st.text_input(
            "Pause until HH:MM",
            value="18:30",
            key=f"input_until_{worker_ip}",
            placeholder="HH:MM (e.g. 18:30)",
            label_visibility="collapsed",
            help="Time when the node will automatically resume (e.g. 18:30)",
        )
    with col_u_btn:
        if st.button("⏰ Pause Until", key=f"btn_until_{worker_ip}", use_container_width=True):
            try:
                api_client.set_pause(token, worker_ip, action="pause", mode="temporal", until_time=u_time_val.strip())
                st.warning(f"Node {worker_ip} paused until {u_time_val.strip()}.")
                st.rerun()
            except Exception as pe:
                st.error(f"Error: {pe}")


def render_node_maintenance_section(worker_ip: str, api_client: Any, token: str) -> None:
    """Renders remote maintenance buttons for invoker node.

    Args:
        worker_ip: Worker node IP address.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("##### 🛠️ Remote Maintenance")
    col_rem1, col_rem2 = st.columns(2)
    with col_rem1:
        if st.button("🔄 Restart Service", key=f"btn_restart_{worker_ip}", use_container_width=True, help="Restarts invoker daemon via Celery"):
            try:
                r_res = api_client.restart_node_service(token, worker_ip)
                st.info(r_res.get("message", "Signal sent"))
            except Exception as re_e:
                st.error(f"Error: {re_e}")
    with col_rem2:
        if st.button("🧹 Prune Docker", key=f"btn_prune_{worker_ip}", use_container_width=True, help="Executes docker system prune -f"):
            try:
                p_res = api_client.prune_node_docker(token, worker_ip)
                st.success(p_res.get("message", "Docker pruned"))
            except Exception as pr_e:
                st.error(f"Error: {pr_e}")
    st.caption(f"🔗 [🌐 Open Node Dozzle Stream](http://{worker_ip}:8888)")
