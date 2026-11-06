"""History search, filtering, and study details inspection components."""

from typing import Any, Dict, List
import pandas as pd
import streamlit as st


def render_study_inspectors(target_study: Dict[str, Any], api_client: Any, token: str) -> None:
    """Renders reproducibility manifest, diagnostics, and log inspector for a study.

    Args:
        target_study: Target study record dictionary.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    study_id = target_study.get("study_id", "")
    with st.expander("📋 Reproducibility Manifest (Docker Run & YAML)", expanded=False):
        try:
            repro = api_client.get_study_reproducibility(token, study_id)
            st.caption(f"SHA256 Fingerprint: `{repro.get('sha256_fingerprint')}` | Generated: `{repro.get('generated_at')}`")
            st.markdown("**Direct Reproduction Docker Command:**")
            st.code(repro.get("docker_run_command"), language="bash")
            st.markdown("**YAML Configuration Manifest:**")
            st.code(repro.get("training_yaml"), language="yaml")
        except Exception as rpe:
            st.warning(f"Could not generate the reproducibility manifest: {rpe}")

    with st.expander("🩺 Root Cause Failure Diagnostics", expanded=(target_study.get("status") == "failed")):
        try:
            diag = api_client.get_task_diagnostics(token, study_id)
            st.write(f"**Diagnostic Status:** `{diag.get('status')}`")
            st.markdown(f"**Root Cause:** {diag.get('root_cause', 'N/A')}")
            s_act = diag.get("suggested_action")
            if s_act:
                st.info(f"💡 **Suggested Action:**\n{s_act}")
            if diag.get("error"):
                st.code(diag.get("error"), language="text")
        except Exception as d_err:
            st.caption(f"Diagnostics not available: {d_err}")

    with st.expander("📄 Task Execution Logs", expanded=False):
        try:
            log_res = api_client.get_task_logs(token, study_id, limit=100)
            lines = log_res.get("logs", log_res.get("lines", []))
            if lines:
                st.code("\n".join(lines), language="log")
            else:
                st.caption("No log lines stored for this study.")
        except Exception as l_err:
            st.caption(f"Logs unavailable: {l_err}")


def render_history_tab(raw_history: List[Dict[str, Any]], current_user: str, api_client: Any, token: str) -> None:
    """Renders historical search filters, study table, and inspectors.

    Args:
        raw_history: List of historical study dictionaries.
        current_user: Authenticated operator username.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 🔍 Search Filters")
    col_s1, col_s2 = st.columns([3, 1])
    with col_s1:
        search_query = st.text_input(
            "Search",
            placeholder="Search by study name, study ID, dataset, or model...",
            key="hist_search_input",
            label_visibility="collapsed",
        )
    with col_s2:
        only_mine = st.checkbox("👤 My studies only", value=False, key="hist_cb_only_mine")

    all_authors = sorted(list({h.get("author", "Unknown") for h in raw_history if h.get("author")}))
    all_nodes = sorted(list({h.get("destination_node", "N/A") for h in raw_history if h.get("destination_node")}))

    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    with col_f1:
        sel_author = st.selectbox("Submitter / Author", options=["All"] + all_authors, key="hist_filter_author")
    with col_f2:
        sel_node = st.selectbox("Assigned Node", options=["All"] + all_nodes, key="hist_filter_node")
    with col_f3:
        sel_status = st.selectbox("Status", options=["All", "completed", "running", "failed"], key="hist_filter_status")
    with col_f4:
        limit_val = st.selectbox("Record Limit", options=[20, 50, 100], index=1, key="hist_filter_limit")

    filtered = raw_history
    if only_mine:
        filtered = [h for h in filtered if current_user.lower() in str(h.get("author", "")).lower()]
    elif sel_author != "All":
        filtered = [h for h in filtered if sel_author.lower() in str(h.get("author", "")).lower()]

    if sel_node != "All":
        filtered = [h for h in filtered if sel_node.lower() in str(h.get("destination_node", "")).lower()]
    if sel_status != "All":
        filtered = [h for h in filtered if h.get("status") == sel_status]

    if search_query:
        sq = search_query.lower().strip()
        filtered = [
            h for h in filtered
            if sq in str(h.get("study_name", "")).lower()
            or sq in str(h.get("study_id", "")).lower()
            or sq in str(h.get("dataset", "")).lower()
            or sq in str(h.get("model", "")).lower()
        ]

    filtered = filtered[:limit_val]
    st.caption(f"Showing {len(filtered)} of {len(raw_history)} recorded studies:")

    if not filtered:
        st.info("No studies match the search criteria.")
        return

    table_data = []
    for h in filtered:
        st_icon = "🟢" if h.get("status") == "completed" else ("⚡" if h.get("status") == "running" else "🔴")
        table_data.append({
            "Status": f"{st_icon} {h.get('status')}",
            "Study Name": h.get("study_name", h.get("study_id")),
            "Submitter": h.get("author", "Unknown"),
            "Target Node": h.get("destination_node", "wyolo_gpu_queue"),
            "Model": h.get("model", "N/A"),
            "Dataset": h.get("dataset", "N/A"),
            "Started": h.get("start_time", "N/A"),
            "Study ID": h.get("study_id"),
        })
    st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)

    st.markdown("##### 🔍 Inspect Study Details")
    study_choices = [f"{h.get('study_name', h.get('study_id'))} ({h.get('study_id')[:8]})" for h in filtered]
    selected_inspect = st.selectbox("Select a study to view its configuration:", options=study_choices, key="hist_inspect_sel")
    if selected_inspect:
        target_study = filtered[study_choices.index(selected_inspect)]
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            st.write(f"• **Full Study ID:** `{target_study.get('study_id')}`")
            st.write(f"• **Author / Submitter:** `{target_study.get('author')}`")
            st.write(f"• **Node / Host:** `{target_study.get('destination_node')}`")
            st.write(f"• **Dataset:** `{target_study.get('dataset')}`")
        with col_d2:
            st.write(f"• **Model:** `{target_study.get('model')}`")
            st.write(f"• **Status:** `{target_study.get('status')}`")
            st.write(f"• **Start Date:** `{target_study.get('start_time')}`")
            if target_study.get("error"):
                st.error(f"Recorded error: {target_study.get('error')}")

        render_study_inspectors(target_study, api_client, token)
