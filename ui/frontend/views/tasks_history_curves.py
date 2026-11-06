"""Study history and Optuna learning curves tabs for tasks view."""

from typing import Any
import pandas as pd
import streamlit as st


def render_tasks_history_tab(current_user: str, api_client: Any, token: str) -> None:
    """Renders historical studies and diagnostics tab.

    Args:
        current_user: Authenticated operator username.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 🔍 Historical Studies & Diagnostics")
    col_s1, col_s2 = st.columns([3, 1])
    with col_s1:
        search_query = st.text_input(
            "Text search",
            placeholder="Search by study name, study ID, dataset, or model...",
            key="tview_search_input",
            label_visibility="collapsed",
        )
    with col_s2:
        only_mine = st.checkbox("👤 My studies only", value=False, key="tview_cb_only_mine")

    try:
        raw_history = api_client.list_task_history(token, limit=100)
    except Exception as he:
        st.error(f"Failed to load study history: {he}")
        raw_history = []

    all_authors = sorted(list({h.get("author", "Unknown") for h in raw_history if h.get("author")}))
    all_nodes = sorted(list({h.get("destination_node", "N/A") for h in raw_history if h.get("destination_node")}))

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    with col_f1:
        sel_author = st.selectbox("Submitter / Author", options=["All"] + all_authors, key="tview_filter_author")
    with col_f2:
        sel_node = st.selectbox("Assigned Node", options=["All"] + all_nodes, key="tview_filter_node")
    with col_f3:
        sel_status = st.selectbox("Status", options=["All", "running", "completed", "failed"], key="tview_filter_status")
    with col_f4:
        limit_val = st.selectbox("Record Limit", options=[20, 50, 100], index=1, key="tview_filter_limit")

    filtered_history = raw_history
    if only_mine:
        filtered_history = [h for h in filtered_history if current_user.lower() in str(h.get("author", "")).lower()]
    elif sel_author != "All":
        filtered_history = [h for h in filtered_history if sel_author.lower() in str(h.get("author", "")).lower()]

    if sel_node != "All":
        filtered_history = [h for h in filtered_history if sel_node.lower() in str(h.get("destination_node", "")).lower()]
    if sel_status != "All":
        filtered_history = [h for h in filtered_history if h.get("status") == sel_status]

    if search_query:
        sq = search_query.lower().strip()
        filtered_history = [
            h for h in filtered_history
            if sq in str(h.get("study_name", "")).lower()
            or sq in str(h.get("study_id", "")).lower()
            or sq in str(h.get("dataset", "")).lower()
            or sq in str(h.get("model", "")).lower()
        ]

    filtered_history = filtered_history[:limit_val]
    st.caption(f"Showing {len(filtered_history)} of {len(raw_history)} studies registered in Redis:")

    if not filtered_history:
        st.info("No studies match the search criteria.")
        return

    table_data = []
    for h in filtered_history:
        st_icon = "🟢" if h.get("status") == "completed" else ("⚡" if h.get("status") == "running" else "🔴")
        table_data.append({
            "Status": f"{st_icon} {h.get('status')}",
            "Study Name": h.get("study_name", h.get("study_id")),
            "Submitted By": h.get("author", "Unknown"),
            "Target Node": h.get("destination_node", "wyolo_gpu_queue"),
            "Model": h.get("model", "N/A"),
            "Dataset": h.get("dataset", "N/A"),
            "Started": h.get("start_time", "N/A"),
            "Study ID": h.get("study_id"),
        })

    st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)


def render_tasks_curves_tab(api_client: Any, token: str) -> None:
    """Renders Optuna curves and parameter tables tab.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 📈 Learning Curves & Trial Evolution (Optuna)")
    st.caption("Visualize objective metric (Accuracy / Fitness / mAP50) across trials.")

    try:
        raw_history = api_client.list_task_history(token, limit=100)
    except Exception:
        raw_history = []

    if not raw_history:
        st.info("No studies available to plot metrics.")
        return

    study_metric_choices = {
        f"{h.get('study_name', h.get('study_id'))} [{h.get('status')}]": h.get("study_id")
        for h in raw_history
    }
    selected_metric_label = st.selectbox(
        "Select the study to analyze:",
        options=list(study_metric_choices.keys()),
        key="tview_sel_study_metric",
    )
    selected_metric_id = study_metric_choices[selected_metric_label]

    try:
        metrics_points = api_client.get_study_metrics(token, selected_metric_id)
    except Exception as me:
        st.error(f"Failed to fetch Optuna metrics: {me}")
        metrics_points = []

    if not metrics_points:
        st.info(f"Study `{selected_metric_id}` has not recorded any metric points in Redis yet.")
        return

    df_metrics = pd.DataFrame(metrics_points)
    best_val = df_metrics["fitness"].max()
    best_trial_row = df_metrics[df_metrics["fitness"] == best_val].iloc[0]

    col_m1, col_m2 = st.columns([1, 3])
    with col_m1:
        st.metric(label="🏆 Best Value (Fitness / Acc)", value=f"{best_val:.4f}")
        st.write(f"• **Best Trial:** `#{int(best_trial_row['trial'])}`")
        st.write(f"• **Total Recorded Trials:** `{len(df_metrics)}`")
    with col_m2:
        st.line_chart(df_metrics.set_index("trial")["fitness"])

    with st.expander("📊 View Full Trials & Parameters Table"):
        st.dataframe(df_metrics, use_container_width=True, hide_index=True)
