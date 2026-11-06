"""Active training workload monitor and Kubernetes pod controls component."""

from typing import Any, Dict
import pandas as pd
import streamlit as st


def render_task_card(task: Dict[str, Any], api_client: Any, token: str) -> None:
    """Renders single active task card with logs, diagnostics, and pod controls.

    Args:
        task: Active task data dictionary.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    study_id = task.get("study_id", "")
    study_name = task.get("study_name", study_id)
    author = task.get("author", "Unknown")
    dest_node = task.get("destination_node", task.get("invoker", "wyolo_gpu_queue"))
    model = task.get("model", "N/A")
    start_time = task.get("start_time", "N/A")
    progress = task.get("progress", {})
    completed_trials = progress.get("completed_trials", 0)
    total_trials = progress.get("total_trials", 1)

    pod_name = task.get("k8s_pod_name", f"executor-{study_id[:8]}")
    pod_phase = task.get("k8s_pod_phase", "Running")
    phase_badge = "🟢 Running" if pod_phase == "Running" else ("🔴 Failed" if pod_phase == "Failed" else ("🟡 Pending" if pod_phase == "Pending" else f"⚙️ {pod_phase}"))
    dozzle_url = task.get("dozzle_url", "http://localhost:8888")

    with st.container(border=True):
        col_t1, col_t2 = st.columns([3, 1])
        with col_t1:
            st.markdown(f"### 🎯 `{study_name}`")
            st.write(f"• **Submitted by:** `{author}` | **Assigned Node:** `{dest_node}`")
            st.write(f"• **Model:** `{model}` | **Dataset:** `{task.get('dataset', 'N/A')}`")
            st.write(f"• **K8s Pod:** `{pod_name}` [{phase_badge}] | **Started:** `{start_time}`")

            if total_trials > 0:
                pct = min(completed_trials / total_trials, 1.0)
                st.progress(pct, text=f"Trial Progress: {completed_trials}/{total_trials} ({int(pct*100)}%)")

            epoch_prog = task.get("epoch_progress")
            if epoch_prog:
                curr_ep = epoch_prog.get("epoch", 0)
                tot_ep = max(epoch_prog.get("total_epochs", 1), 1)
                ep_pct = min(curr_ep / tot_ep, 1.0)
                ep_text = f"Epoch {curr_ep}/{tot_ep}"
                if epoch_prog.get("loss") is not None:
                    ep_text += f" | Loss: {epoch_prog.get('loss'):.4f}"
                if epoch_prog.get("top1") is not None:
                    ep_text += f" | Top-1: {epoch_prog.get('top1')*100:.1f}%"
                st.progress(ep_pct, text=ep_text)

        with col_t2:
            st.markdown(f"[🌐 Open Dozzle Stream]({dozzle_url})")
            if st.button("💥 Evict K8s Pod", key=f"dview_killpod_{study_id}", type="primary", use_container_width=True, help="Force terminates the Kubernetes Pod immediately"):
                try:
                    k_res = api_client.kill_task_pod(token, study_id)
                    st.warning(k_res.get("message", "Pod evicted"))
                    st.rerun()
                except Exception as ke:
                    st.error(f"Error evicting pod: {ke}")

            if st.button("🛑 Cancel Study", key=f"btn_cancel_{study_id}", type="secondary", use_container_width=True):
                try:
                    api_client.cancel_task(token, study_id)
                    st.warning(f"Cancellation signal sent for {study_id}.")
                    st.rerun()
                except Exception as ce:
                    st.error(f"Failed to cancel study: {ce}")

        col_exp1, col_exp2, col_exp3 = st.columns(3)
        with col_exp1:
            with st.expander(f"📄 Live Logs ({study_id[:8]}...)", expanded=False):
                try:
                    logs_res = api_client.get_task_logs(token, study_id, limit=50)
                    log_lines = logs_res.get("logs", logs_res.get("lines", []))
                    if log_lines:
                        st.code("\n".join(log_lines), language="log")
                    else:
                        st.caption("No log stream lines recorded yet.")
                except Exception as le:
                    st.caption(f"Could not load logs: {le}")

        with col_exp2:
            with st.expander(f"🩺 Diagnostics ({study_id[:8]}...)", expanded=False):
                try:
                    diag_res = api_client.get_task_diagnostics(token, study_id)
                    st.write(f"**Status:** `{diag_res.get('status')}`")
                    st.write(f"**Root Cause:** {diag_res.get('root_cause', 'N/A')}")
                    s_act = diag_res.get("suggested_action")
                    if s_act:
                        st.info(f"💡 **Suggested Action:**\n{s_act}")
                except Exception as de:
                    st.caption(f"Diagnostics unavailable: {de}")

        with col_exp3:
            with st.expander(f"☸️ K8s Events ({pod_name})", expanded=False):
                try:
                    k8s_data = api_client.get_task_k8s_events(token, study_id)
                    ev_list = k8s_data.get("events", [])
                    if ev_list:
                        st.dataframe(pd.DataFrame(ev_list), use_container_width=True, hide_index=True)
                    else:
                        st.caption("No K8s events recorded.")
                except Exception as kee:
                    st.caption(f"K8s events unavailable: {kee}")


def render_active_workloads(api_client: Any, token: str) -> None:
    """Renders active workloads and training monitoring section.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.subheader("⚡ Training Jobs Running on the Cluster")
    st.caption("Monitor trial progress and manage running tasks.")

    try:
        active_tasks = api_client.list_active_tasks(token)
    except Exception as ae:
        st.error(f"Failed to load active tasks: {ae}")
        active_tasks = []

    if not active_tasks:
        st.info("No training jobs are currently running.")
        return

    for task in active_tasks:
        render_task_card(task, api_client, token)
