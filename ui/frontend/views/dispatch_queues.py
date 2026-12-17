"""Celery queues monitor, backlog estimation, and task prioritization component."""

from typing import Any, Dict, List
import streamlit as st


def render_jam_alert(queues_data: Dict[str, Any], api_client: Any, token: str) -> None:
    """Renders jam alert banner if cluster queue deadlock is detected.

    Args:
        queues_data: Queues status dictionary.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    if queues_data.get("jam_alert", False):
        st.error(f"🚨 **{queues_data.get('jam_reason')}**")
        col_j1, col_j2 = st.columns([3, 1])
        with col_j1:
            st.caption("Jobs cannot progress if nodes are not consuming from the public queue.")
        with col_j2:
            if st.button("▶️ Resume All Nodes", key="dview_jam_resume_all", use_container_width=True):
                try:
                    for inv in api_client.list_invokers(token):
                        api_client.set_pause(token, inv["worker_ip"], action="resume")
                    st.success("Resume signal broadcast to all nodes.")
                    st.rerun()
                except Exception as re_err:
                    st.error(f"Error resuming nodes: {re_err}")


def render_queue_kpi_cards(queues_data: Dict[str, Any]) -> None:
    """Renders top level queue metrics and backlog ETA cards.

    Args:
        queues_data: Queues status dictionary.

    Returns:
        None.
    """
    global_queues = queues_data.get("global_queues", {})
    node_queues = queues_data.get("node_queues", {})
    backlog_eta = queues_data.get("backlog_eta_minutes", 0.0)

    col_m1, col_m2, col_m3, col_m4, col_m5 = st.columns(5)
    with col_m1:
        st.metric(
            label="⚡ Global Public Queue",
            value=f"{global_queues.get('wyolo_gpu_queue', 0)} tasks",
            help="Default shared queue (wyolo_gpu_queue). Any available invoker node takes tasks here.",
        )
    with col_m2:
        st.metric(
            label="🔥 High Priority",
            value=f"{global_queues.get('gpus_high', 0)} tasks",
            help="Priority queue (gpus_high). Serviced before normal workloads.",
        )
    with col_m3:
        st.metric(
            label="📦 Low Priority",
            value=f"{global_queues.get('gpus_low', 0)} tasks",
            help="Background queue (gpus_low). Serviced during low utilization windows.",
        )
    with col_m4:
        st.metric(
            label="🎯 Node-Targeted",
            value=f"{sum(node_queues.values())} tasks",
            help="Tasks routed specifically to individual worker IPs.",
        )
    with col_m5:
        eta_h = backlog_eta / 60.0
        st.metric(
            label="⏳ Backlog ETA",
            value=f"~{eta_h:.1f} h" if eta_h >= 1.0 else f"~{backlog_eta:.0f} min",
            help="Estimated turnaround time for queued tasks given active compute nodes.",
        )


def render_pending_tasks_list(pending_tasks: List[Dict[str, Any]], total_queued: int, api_client: Any, token: str) -> None:
    """Renders interactive list of queued tasks with queue promotion and reassignment.

    Args:
        pending_tasks: List of pending task dictionaries.
        total_queued: Total number of queued items.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    if not pending_tasks:
        st.info("No pending tasks in any Celery queue.")
        return

    all_authors = ["All"] + sorted(list({t.get("author", "Unknown") for t in pending_tasks if t.get("author")}))
    col_f_auth, _ = st.columns([1.5, 3])
    with col_f_auth:
        sel_auth = st.selectbox("Filter waitlist by author:", options=all_authors, key="dview_filter_auth_waitlist")

    shown_tasks = pending_tasks if sel_auth == "All" else [t for t in pending_tasks if t.get("author") == sel_auth]

    st.markdown(f"##### Detailed Waitlist ({len(shown_tasks)} shown / {total_queued} total):")
    for t in shown_tasks:
        tid = t.get("task_id", "N/A")
        t_study = t.get("study_name", tid)
        t_author = t.get("author", "Unknown")
        t_prio = t.get("priority", "NORMAL")
        t_queue = t.get("queue_name", t.get("queue", "wyolo_gpu_queue"))
        t_model = t.get("model", "N/A")

        with st.container(border=True):
            col_pt1, col_pt2, col_pt3, col_pt4 = st.columns([2.5, 1, 1, 1])
            with col_pt1:
                st.markdown(f"**`{t_study}`** | Priority: `{t_prio}` | Queue: `{t_queue}`")
                st.caption(f"Task ID: `{tid}` | Author: `{t_author}` | Model: `{t_model}`")
            with col_pt2:
                if t_queue != "wyolo_gpu_queue":
                    if st.button("🔀 To Public Queue", key=f"dview_pub_{tid}", help="Move to public queue", use_container_width=True):
                        try:
                            res = api_client.reassign_celery_task(token, tid, target_queue="wyolo_gpu_queue")
                            st.success(res.get("message", "Reassigned"))
                            st.rerun()
                        except Exception as r_err:
                            st.error(f"Error reassigning: {r_err}")
            with col_pt3:
                if t_queue != "gpus_high":
                    if st.button("⚡ Promote HIGH", key=f"dview_prom_{tid}", use_container_width=True):
                        try:
                            res = api_client.promote_celery_task(token, tid, target_queue="gpus_high")
                            st.success(f"Promoted to gpus_high: {res.get('status')}")
                            st.rerun()
                        except Exception as pe:
                            st.error(f"Promotion failed: {pe}")
            with col_pt4:
                if st.button("🗑️ Purge", key=f"dview_del_{tid}", type="secondary", use_container_width=True):
                    try:
                        res = api_client.delete_celery_task(token, tid)
                        st.warning(f"Task purged: {res.get('status')}")
                        st.rerun()
                    except Exception as de:
                        st.error(f"Purge failed: {de}")


def render_celery_queues_section(api_client: Any, token: str) -> None:
    """Renders Celery queues telemetry, backlog analysis, and waitlist manager.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.subheader("📋 Celery Queues & Waitlist Manager")
    st.caption("Inspect waiting queues, reassign node-targeted tasks to public fabric, and manage priorities.")

    try:
        queues_data = api_client.get_celery_queues(token)
        render_jam_alert(queues_data, api_client, token)
        render_queue_kpi_cards(queues_data)
        st.divider()
        render_pending_tasks_list(queues_data.get("tasks", []), queues_data.get("total_queued", 0), api_client, token)
    except Exception as qe:
        st.error(f"Failed to load Celery queues: {qe}")
