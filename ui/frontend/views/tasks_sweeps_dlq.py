"""Optuna sweeps aggregator and DLQ quarantine management components."""

from typing import Any
import pandas as pd
import streamlit as st


def render_optuna_sweeps_tab(api_client: Any, token: str) -> None:
    """Renders Optuna sweeps aggregator and batch trial controls.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 🗃️ Optuna Sweeps & Multi-Trial Aggregator")
    st.caption("Supervise hyperparameter sweeps grouped by study, track convergence, and batch cancel trials.")

    try:
        sweeps_res = api_client.list_optuna_sweeps(token)
        total_sweeps = sweeps_res.get("total_sweeps", 0)
        sweeps_list = sweeps_res.get("sweeps", [])

        col_sw1, col_sw2, col_sw3 = st.columns(3)
        with col_sw1:
            st.metric("Total Sweeps", total_sweeps)
        with col_sw2:
            active_sweeps_count = sum(s.get("active_trials", 0) for s in sweeps_list)
            st.metric("Active Running Trials", active_sweeps_count)
        with col_sw3:
            best_global_metric = max([s.get("best_metric") for s in sweeps_list if s.get("best_metric") is not None] or [0.0])
            st.metric("Best Global Metric (mAP50)", f"{best_global_metric:.4f}")

        if not sweeps_list:
            st.info("No active or archived Optuna sweeps found on the cluster.")
            return

        for sweep in sweeps_list:
            s_name = sweep.get("sweep_name", "Unknown Sweep")
            with st.expander(f"📦 Sweep: **{s_name}** ({sweep.get('total_trials', 0)} trials, {sweep.get('active_trials', 0)} active)", expanded=sweep.get("active_trials", 0) > 0):
                c1, c2, c3, c4 = st.columns([2, 1, 1, 1.5])
                with c1:
                    st.write(f"• **Completed:** `{sweep.get('completed_trials', 0)}` | **Failed:** `{sweep.get('failed_trials', 0)}`")
                    if sweep.get("best_metric") is not None:
                        st.write(f"• **Best mAP50:** `{sweep.get('best_metric'):.4f}` (Trial `{sweep.get('best_trial_id', '')[:8]}`)")
                with c2:
                    st.metric("Total Trials", sweep.get("total_trials", 0))
                with c3:
                    st.metric("Active", sweep.get("active_trials", 0))
                with c4:
                    if sweep.get("active_trials", 0) > 0:
                        if st.button("🛑 Cancel Sweep", key=f"tview_cancel_sweep_{s_name}", type="secondary", use_container_width=True):
                            try:
                                c_res = api_client.cancel_optuna_sweep(token, s_name)
                                st.success(c_res.get("message", "Sweep cancelled"))
                                st.rerun()
                            except Exception as ce:
                                st.error(f"Error cancelling sweep: {ce}")

                trials = sweep.get("trials", [])
                if trials:
                    st.markdown("**Sweep Trials Detail:**")
                    st.dataframe(pd.DataFrame(trials), use_container_width=True, hide_index=True)
    except Exception as sw_err:
        st.error(f"Error loading Optuna sweeps: {sw_err}")


def render_dlq_tab(api_client: Any, token: str) -> None:
    """Renders Dead Letter Queue (DLQ) quarantine tab.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 🧯 Dead Letter Queue (DLQ) Quarantine")
    st.caption("Preventative isolation of workloads with repeated failures or fatal exceptions (CUDA assert, OOM, NaN loss).")

    try:
        dlq_res = api_client.list_quarantined_tasks(token)
        dlq_tasks = dlq_res.get("tasks", [])
        total_dlq = dlq_res.get("total_quarantined", 0)

        if total_dlq > 0:
            st.error(f"⚠️ **{total_dlq} task(s) quarantined:** These jobs were halted to prevent cascading node failures.")
        else:
            st.success("✅ **Quarantine queue is empty:** No poison pill tasks or active critical exceptions detected.")

        if dlq_tasks:
            for t in dlq_tasks:
                tid = t.get("task_id")
                sid = t.get("study_id")
                with st.expander(f"🚨 Task `{tid}` — {t.get('last_error', 'Error')[:60]}...", expanded=True):
                    c_q1, c_q2 = st.columns([3, 1])
                    with c_q1:
                        st.write(f"• **Study ID:** `{sid}`")
                        st.write(f"• **Execution Node:** `{t.get('worker_ip', 'Unknown')}`")
                        st.write(f"• **Failed Retry Count:** `{t.get('failure_count', 0)}`")
                        st.write(f"• **Root Cause:** `{t.get('root_cause', 'N/A')}`")
                        st.code(t.get("last_error", "No error trace"), language="text")
                    with c_q2:
                        if st.button("🔄 Retry Task", key=f"dlq_retry_{tid}", use_container_width=True):
                            try:
                                r_res = api_client.retry_quarantined_task(token, tid)
                                st.success(r_res.get("message", "Task re-queued"))
                                st.rerun()
                            except Exception as re:
                                st.error(f"Error retrying task: {re}")

                        if st.button("🗑️ Purge from DLQ", key=f"dlq_purge_{tid}", type="secondary", use_container_width=True):
                            try:
                                p_res = api_client.purge_quarantined_task(token, tid)
                                st.success(p_res.get("message", "Task purged"))
                                st.rerun()
                            except Exception as pe:
                                st.error(f"Error purging task: {pe}")
    except Exception as dlq_err:
        st.error(f"Error loading DLQ quarantine: {dlq_err}")
