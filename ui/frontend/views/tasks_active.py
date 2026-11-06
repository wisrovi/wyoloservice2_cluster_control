"""Active running tasks and live logs tab component."""

from typing import Any, Dict
import pandas as pd
import streamlit as st


def render_active_tasks_tab(api_client: Any, token: str) -> None:
    """Renders active training tasks with progress, Dozzle stream, live logs, and K8s events.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### ⚡ Active Running Tasks")
    st.caption("Real-time progress bars at trial and epoch level, live log streaming, and study cancellation.")

    try:
        active_tasks = api_client.list_active_tasks(token)
    except Exception as e:
        st.error(f"Failed to load active tasks: {e}")
        active_tasks = []

    if not active_tasks:
        st.info("No training jobs are currently running on the cluster.")
        return

    for task in active_tasks:
        study_id = task.get("study_id")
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
                st.markdown(f"### 🎯 Study: `{study_name}`")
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
                if st.button("💥 Evict K8s Pod", key=f"tview_killpod_{study_id}", type="primary", use_container_width=True, help="Evicts Kubernetes pod immediately"):
                    try:
                        k_res = api_client.kill_task_pod(token, study_id)
                        st.warning(k_res.get("message", "Pod evicted"))
                        st.rerun()
                    except Exception as ke:
                        st.error(f"Error evicting pod: {ke}")

                if st.button("🛑 Cancel Study", key=f"tview_cancel_{study_id}", type="secondary", use_container_width=True):
                    try:
                        api_client.cancel_task(token, study_id)
                        st.warning(f"Cancellation signal sent for {study_id}.")
                        st.rerun()
                    except Exception as ce:
                        st.error(f"Failed to cancel: {ce}")

            col_lv1, col_lv2 = st.columns(2)
            with col_lv1:
                with st.expander(f"📄 Live Logs ({study_id[:8]}...)", expanded=False):
                    try:
                        logs_res = api_client.get_task_logs(token, study_id, limit=60)
                        lines = logs_res.get("logs", logs_res.get("lines", []))
                        if lines:
                            st.code("\n".join(lines), language="log")
                        else:
                            st.caption("No log stream lines recorded yet.")
                    except Exception as le:
                        st.caption(f"Could not load logs: {le}")

            with col_lv2:
                with st.expander(f"☸️ K8s Pod Events ({pod_name})", expanded=False):
                    try:
                        k8s_data = api_client.get_task_k8s_events(token, study_id)
                        ev_list = k8s_data.get("events", [])
                        if ev_list:
                            st.dataframe(pd.DataFrame(ev_list), use_container_width=True, hide_index=True)
                        else:
                            st.caption("No Kubernetes events found for this Pod.")
                    except Exception as kee:
                        st.caption(f"Could not load K8s events: {kee}")
