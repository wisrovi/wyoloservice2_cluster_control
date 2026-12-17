"""Helper rendering components for cluster overview dashboard.

Provides widgets for KPIs, health watchdog, smoke test controls, and node grids.
"""

from typing import Any, Dict
import pandas as pd
import streamlit as st


def render_overview_kpis(data: Dict[str, Any]) -> None:
    """Renders top level KPI metrics cards.

    Args:
        data: Overview telemetry dictionary.

    Returns:
        None.
    """
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric(label="🖥️ Total Nodes", value=data.get("total_nodes", 0))
    with col2:
        st.metric(label="🟢 Active Nodes", value=data.get("active_nodes", 0))
    with col3:
        st.metric(label="⏸️ Paused Nodes", value=data.get("paused_nodes", 0))
    with col4:
        st.metric(label="⚡ Total GPUs", value=data.get("total_gpus", 0))
    with col5:
        st.metric(label="🚀 Active Tasks", value=data.get("active_trials_count", 0))


def render_overview_health(health: Dict[str, Any]) -> None:
    """Renders health monitor and watchdog cards.

    Args:
        health: Health diagnostics dictionary.

    Returns:
        None.
    """
    st.subheader("🚨 Cluster Health Monitor & Watchdog")
    col_h1, col_h2, col_h3, col_h4, col_h5 = st.columns(5)
    with col_h1:
        st.metric(
            label="📡 Redis Broker",
            value="OK" if health.get("redis_status") == "healthy" else "ERROR",
            delta=f"{health.get('redis_latency_ms', 0)} ms latency",
            delta_color="normal" if health.get("redis_status") == "healthy" else "inverse",
        )
    with col_h2:
        st.metric(
            label="🩺 Healthy Nodes",
            value=f"{health.get('healthy_nodes', 0)} / {health.get('total_nodes', 0)}",
        )
    with col_h3:
        zombies = health.get("zombie_nodes", [])
        st.metric(
            label="⚠️ Disconnected Nodes",
            value=len(zombies),
            delta_color="inverse" if zombies else "normal",
        )
    with col_h4:
        st.metric(
            label="📂 Samba CIFS",
            value="ONLINE" if health.get("storage_samba") == "healthy" else "DEGRADED",
        )
    with col_h5:
        st.metric(
            label="🪣 MinIO S3",
            value="ONLINE" if health.get("storage_minio") == "healthy" else "DEGRADED",
        )

    if zombies:
        st.warning(f"⚠️ Nodes not responding to Celery broadcast: {', '.join(zombies)}")
    else:
        st.success("✅ All invokers are reporting periodic heartbeats and active Celery queues.")


def render_smoke_and_k8s_controls(api_client: Any, token: str) -> None:
    """Renders one-click smoke test and Kubernetes pod maintenance actions.

    Args:
        api_client: ClusterApiClient instance.
        token: Authentication token.

    Returns:
        None.
    """
    col_st1, col_st2 = st.columns(2)
    with col_st1:
        with st.expander("🧪 Cluster Smoke Test (1-Click)", expanded=False):
            st.caption("Verifies CIFS Samba connectivity, MinIO S3 access, and GPU availability across online nodes.")
            if st.button("🚀 Start Smoke Test", key="btn_run_smoke_test", type="primary", use_container_width=True):
                try:
                    with st.spinner("Executing smoke test on cluster nodes..."):
                        res_smoke = api_client.run_cluster_smoke_test(token)
                        st.session_state["cluster_smoke_result"] = res_smoke
                        st.rerun()
                except Exception as s_err:
                    st.error(f"Error executing smoke test: {s_err}")

            if "cluster_smoke_result" in st.session_state:
                smoke_data = st.session_state["cluster_smoke_result"]
                s_stat = smoke_data.get("status", "unknown").upper()
                s_total = smoke_data.get("total_nodes", 0)
                dispatched = smoke_data.get("dispatched_nodes", [])
                s_badge = "🟢 PASSED" if s_stat == "SUCCESS" else "🔴 FAILED"
                st.write(f"**Result:** `{s_badge}` | **Nodes:** `{len(dispatched)}/{s_total}`")

                det_rows = smoke_data.get("results", [])
                if det_rows:
                    df_smoke = pd.DataFrame(det_rows)
                    st.dataframe(df_smoke[["worker_ip", "gpu_model", "status", "latency_ms"]], use_container_width=True, hide_index=True)

    with col_st2:
        with st.expander("☸️ Kubernetes Pod Maintenance", expanded=False):
            st.caption("Cleans orphan, evicted, or terminating pods to release GPU locks and hostPath volumes.")
            if st.button("🧹 Purge Stale K8s Pods", key="btn_purge_k8s_pods", use_container_width=True, help="Deletes failed or evicted pods"):
                try:
                    p_res = api_client.purge_stale_k8s_pods(token)
                    st.success(f"✅ {p_res.get('details', 'Pods purged')}")
                    st.caption(f"Released pods: {', '.join(p_res.get('purged_pods', []))}")
                except Exception as pe:
                    st.error(f"Error purging pods: {pe}")
            st.caption("ℹ️ Note: wyolo invokers spin ephemeral pods with tolerations for disk-pressure and memory-pressure.")


def render_workload_and_green_ai(api_client: Any, token: str) -> None:
    """Renders workload distribution charts and Green AI energy metrics.

    Args:
        api_client: ClusterApiClient instance.
        token: Authentication token.

    Returns:
        None.
    """
    st.subheader("📈 Workload Distribution & Trends")
    st.caption("Hourly frequency of training jobs dispatched across the ecosystem.")
    try:
        trends = api_client.get_workload_trends(token)
        hourly = trends.get("hourly_distribution", {})
        busiest = trends.get("busiest_hour", "14:00")
        total_runs = trends.get("total_analyzed", 0)

        col_tr1, col_tr2 = st.columns([1, 3], gap="medium")
        with col_tr1:
            st.metric(label="🔥 Cluster Peak Hour", value=busiest)
            st.write(f"• **Studies Processed:** `{total_runs}`")
            st.caption("Recommendation: schedule large Optuna sweeps during off-peak hours to reduce turnaround time.")
        with col_tr2:
            if hourly:
                df_trends = pd.DataFrame(list(hourly.items()), columns=["Hour", "Studies"]).set_index("Hour")
                st.bar_chart(df_trends, height=180)
    except Exception as te:
        st.caption(f"Unable to compute workload trends: {te}")

    try:
        green = api_client.get_green_ai_metrics(token)
        st.divider()
        st.subheader("🌿 Energy Efficiency & Carbon Footprint (Green AI)")
        st.caption("Cumulative estimate of energy consumption and emissions based on hardware TDP and compute hours.")

        col_g1, col_g2, col_g3, col_g4 = st.columns(4)
        with col_g1:
            st.metric("⚡ Energy Consumed", f"{green.get('estimated_kwh', 0.0)} kWh")
        with col_g2:
            st.metric("🌱 CO₂e Emissions", f"{green.get('estimated_co2_kg', 0.0)} kg")
        with col_g3:
            st.metric("🌳 Equivalent Trees", f"{green.get('trees_offset_equivalent', 0.0)} offset")
        with col_g4:
            st.metric("🚀 Average Efficiency", f"{green.get('avg_efficiency_img_per_watt', 0.45)} img/W")

        with st.expander("📊 View Energy Breakdown by GPU Model"):
            gpu_breakdown = green.get("gpu_breakdown", [])
            if gpu_breakdown:
                st.dataframe(pd.DataFrame(gpu_breakdown), use_container_width=True, hide_index=True)
            st.caption(f"Calculation basis: {green.get('calculation_basis')}")
    except Exception as ge:
        st.caption(f"Unable to compute Green AI metrics: {ge}")
