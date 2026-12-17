"""Dynamic resource allocation sliders, presets, and GPU process inspector."""

from typing import Any, Dict
import streamlit as st


def render_resource_presets(worker_ip: str, total_cores: float, api_client: Any, token: str) -> None:
    """Renders quick preset buttons for maximum, balanced, and quiet allocations.

    Args:
        worker_ip: Target invoker IP address.
        total_cores: Maximum available CPU cores.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.caption("Quick Allocation Profiles:")
    col_pre1, col_pre2, col_pre3 = st.columns(3)
    with col_pre1:
        if st.button("🚀 Maximum", key=f"preset_max_{worker_ip}", use_container_width=True, help="90% VRAM, full RAM, max cores"):
            api_client.update_limits(token, worker_ip, max_gpu_percent=90.0, max_ram="32g", max_cpu_cores=total_cores)
            st.success("Maximum profile applied.")
            st.rerun()
    with col_pre2:
        if st.button("⚖️ Balanced", key=f"preset_bal_{worker_ip}", use_container_width=True, help="50% VRAM, 16g RAM, 4 cores"):
            api_client.update_limits(token, worker_ip, max_gpu_percent=50.0, max_ram="16g", max_cpu_cores=min(4.0, total_cores))
            st.success("Balanced profile applied.")
            st.rerun()
    with col_pre3:
        if st.button("🍃 Quiet", key=f"preset_quiet_{worker_ip}", use_container_width=True, help="25% VRAM, 8g RAM, 2 cores"):
            api_client.update_limits(token, worker_ip, max_gpu_percent=25.0, max_ram="8g", max_cpu_cores=min(2.0, total_cores))
            st.success("Quiet profile applied.")
            st.rerun()


def render_resource_sliders(inv: Dict[str, Any], api_client: Any, token: str) -> None:
    """Renders interactive sliders for VRAM, RAM, CPU, and PyTorch shared memory.

    Args:
        inv: Invoker node dictionary.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    worker_ip = inv.get("worker_ip", "unknown")
    physical = inv.get("physical", {})
    limits = inv.get("limits", {})

    try:
        total_cores = float(physical.get("cpu_cores", 8))
    except Exception:
        total_cores = 8.0

    st.markdown("#### ⚡ Dynamic Resource Allocation")
    render_resource_presets(worker_ip, total_cores, api_client, token)

    current_max_gpu = float(limits.get("max_gpu_percent", 30.0))
    new_max_gpu = st.slider(
        "VRAM Percentage (MAX_GPU %)",
        min_value=10,
        max_value=100,
        value=int(current_max_gpu),
        step=5,
        key=f"slider_gpu_{worker_ip}",
    )

    current_max_ram = str(limits.get("max_ram", "16g"))
    new_max_ram = st.text_input(
        "Container RAM Limit",
        value=current_max_ram,
        key=f"input_ram_{worker_ip}",
    )

    current_cores = min(float(limits.get("max_cpu_cores", total_cores - 1)), total_cores)
    new_max_cores = st.slider(
        "CPU Cores Allocated to Container",
        min_value=1.0,
        max_value=max(total_cores, 1.0),
        value=float(current_cores),
        step=0.5,
        key=f"slider_cpu_{worker_ip}",
    )

    current_shm = float(limits.get("shm_size_gb", 8.0))
    new_shm = st.slider(
        "PyTorch Shared Memory (/dev/shm GiB)",
        min_value=2.0,
        max_value=64.0,
        value=float(current_shm),
        step=2.0,
        key=f"slider_shm_{worker_ip}",
        help="Shared memory emptyDir for YOLO DataLoader; prevents bus error crashes",
    )

    if st.button("💾 Save Limits to Redis", key=f"btn_save_{worker_ip}", type="primary", use_container_width=True):
        try:
            api_client.update_limits(
                token=token,
                worker_ip=worker_ip,
                max_gpu_percent=float(new_max_gpu),
                max_ram=new_max_ram,
                max_cpu_cores=float(new_max_cores),
                shm_size_gb=float(new_shm),
            )
            st.success(f"✅ Saved for {worker_ip} (GPU={new_max_gpu}%, RAM={new_max_ram}, CPU={new_max_cores}, SHM={new_shm}GiB)")
            st.rerun()
        except Exception as se:
            st.error(f"Failed to save limits: {se}")


def render_gpu_process_monitor(worker_ip: str, api_client: Any, token: str) -> None:
    """Renders active GPU compute processes and zombie process killer.

    Args:
        worker_ip: Target invoker IP address.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.expander(f"🔍 Live GPU Processes & Zombie Monitor ({worker_ip})", expanded=False):
        try:
            proc_info = api_client.get_node_gpu_processes(token, worker_ip)
            if proc_info.get("has_zombies") or proc_info.get("zombie_alert"):
                st.error("🚨 **CRITICAL ZOMBIE PROCESS ALERT!** Processes holding VRAM for >24h detected.")
            procs = proc_info.get("processes", [])
            if not procs:
                st.info("No active compute processes using GPU VRAM on this node.")
                return

            st.write(f"**Total Active Processes:** `{len(procs)}`")
            for p in procs:
                col_pinfo, col_pact = st.columns([4, 1])
                with col_pinfo:
                    z_tag = "⚠️ **[ZOMBIE LEAK]**" if p.get("is_zombie") else "⚡ **[ACTIVE]**"
                    p_name = p.get("name") or p.get("process_name", "N/A")
                    vram = p.get("vram_used_mb") or p.get("used_memory_mb", 0)
                    elapsed = p.get("elapsed") or p.get("elapsed_time", "N/A")
                    st.markdown(f"{z_tag} **PID:** `{p.get('pid')}` | **Name:** `{p_name}` | **VRAM:** `{vram:.0f} MB` | **Elapsed:** `{elapsed}`")
                with col_pact:
                    if st.button("🛑 Kill PID", key=f"kill_{worker_ip}_{p.get('pid')}", help="Terminate process"):
                        try:
                            res = api_client.kill_node_gpu_process(token, worker_ip, p.get("pid"))
                            st.success(res.get("message", "Signal sent"))
                            st.rerun()
                        except Exception as ke:
                            st.error(f"Failed to kill process: {ke}")
        except Exception as pe:
            st.caption(f"GPU process telemetry unavailable: {pe}")
