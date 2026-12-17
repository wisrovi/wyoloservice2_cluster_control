"""Optuna learning curves, comparison matrix, and report exporter components."""

from typing import Any, Dict, List
import pandas as pd
import streamlit as st


def render_curves_tab(raw_history: List[Dict[str, Any]], api_client: Any, token: str) -> None:
    """Renders Optuna learning curves tab.

    Args:
        raw_history: List of historical study dictionaries.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 📈 Trial Progress & Objective Metric (Optuna)")
    st.caption("Track fitness / accuracy / mAP progress across iterations.")

    if not raw_history:
        st.info("No recorded studies available to chart metrics.")
        return

    study_metric_choices = {
        f"{h.get('study_name', h.get('study_id'))} [{h.get('status')}]": h.get("study_id")
        for h in raw_history
    }
    selected_metric_label = st.selectbox(
        "Select the study to analyze:",
        options=list(study_metric_choices.keys()),
        key="sel_study_metric_tab",
    )
    selected_metric_id = study_metric_choices[selected_metric_label]

    try:
        metrics_points = api_client.get_study_metrics(token, selected_metric_id)
    except Exception as me:
        st.error(f"Failed to retrieve Optuna metrics: {me}")
        metrics_points = []

    if not metrics_points:
        st.info(f"Study `{selected_metric_id}` has not recorded any metric points in Redis yet.")
        return

    df_metrics = pd.DataFrame(metrics_points)
    best_val = df_metrics["fitness"].max()
    best_trial_row = df_metrics[df_metrics["fitness"] == best_val].iloc[0]

    col_m1, col_m2 = st.columns([1, 3])
    with col_m1:
        st.metric(label="🏆 Best Value (Fitness)", value=f"{best_val:.4f}")
        st.write(f"• **Best Trial:** `#{int(best_trial_row['trial'])}`")
        st.write(f"• **Total Trials:** `{len(df_metrics)}`")
    with col_m2:
        st.line_chart(df_metrics.set_index("trial")["fitness"])

    with st.expander("📊 View Full Trials & Parameters Table"):
        st.dataframe(df_metrics, use_container_width=True, hide_index=True)


def render_compare_tab(raw_history: List[Dict[str, Any]], api_client: Any, token: str) -> None:
    """Renders head-to-head comparison tab.

    Args:
        raw_history: List of historical study dictionaries.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 🔬 Head-to-Head Study Comparison")
    st.caption("Select 2 to 5 studies to compare parameters, architectures, and performance metrics side by side.")

    if not raw_history or len(raw_history) < 2:
        st.info("At least 2 recorded studies are required to run a comparison.")
        return

    study_map = {
        f"{h.get('study_name', h.get('study_id'))} [{h.get('model', 'N/A')}] ({h.get('study_id')[:8]})": h.get("study_id")
        for h in raw_history
    }
    selected_labels = st.multiselect(
        "Select the studies to compare (2 to 5):",
        options=list(study_map.keys()),
        default=list(study_map.keys())[:2],
        key="multisel_compare_studies",
    )
    selected_ids = [study_map[lbl] for lbl in selected_labels if lbl in study_map]

    if st.button("🔬 Compare Selected Studies", type="primary", use_container_width=True, disabled=(len(selected_ids) < 2 or len(selected_ids) > 5)):
        try:
            comp_res = api_client.compare_studies(token, selected_ids)
            st.session_state["active_comparison_result"] = comp_res
        except Exception as ce:
            st.error(f"Failed to compare studies: {ce}")

    if "active_comparison_result" in st.session_state:
        res = st.session_state["active_comparison_result"]
        st.success(f"💡 {res.get('comparison_summary')}")
        comp_studies = res.get("studies", [])
        if comp_studies:
            st.dataframe(pd.DataFrame(comp_studies), use_container_width=True, hide_index=True)


def render_export_tab(raw_history: List[Dict[str, Any]], api_client: Any, token: str) -> None:
    """Renders report exporter and markdown download tab.

    Args:
        raw_history: List of historical study dictionaries.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    st.markdown("#### 📥 Study Report Generator & Download")
    st.caption("Download a technical report in Markdown or CSV format to attach to technical documentation.")

    if not raw_history:
        st.info("No studies available to export.")
        return

    export_choices = {
        f"{h.get('study_name', h.get('study_id'))} ({h.get('study_id')[:8]})": h
        for h in raw_history
    }
    sel_export_label = st.selectbox("Select the study to export:", options=list(export_choices.keys()), key="sel_export_target")
    selected_study = export_choices[sel_export_label]
    sid = selected_study.get("study_id")

    try:
        trials_data = api_client.get_study_metrics(token, sid)
    except Exception:
        trials_data = []

    md_lines = [
        f"# NeuralForge Study Report: {selected_study.get('study_name', sid)}",
        "",
        f"- **Study ID:** `{sid}`",
        f"- **Author:** {selected_study.get('author', 'Unknown')}",
        f"- **Assigned Node:** {selected_study.get('destination_node', 'N/A')}",
        f"- **Model:** `{selected_study.get('model', 'N/A')}`",
        f"- **Dataset:** `{selected_study.get('dataset', 'N/A')}`",
        f"- **Status:** {selected_study.get('status')}",
        f"- **Start Date:** {selected_study.get('start_time', 'N/A')}",
        "",
        "## Optimization Results (Optuna)",
    ]
    if trials_data:
        df_t = pd.DataFrame(trials_data)
        best_t = df_t.sort_values(by="fitness", ascending=False).iloc[0]
        md_lines.append(f"- **Best Fitness:** `{best_t['fitness']:.4f}` (Trial #{int(best_t['trial'])})")
        md_lines.append(f"- **Total Trials Executed:** {len(trials_data)}")
        md_lines.append("")
        md_lines.append("### Trials Table")
        md_lines.append(df_t.to_markdown(index=False))
    else:
        md_lines.append("No detailed trial metrics were recorded.")

    markdown_report = "\n".join(md_lines)
    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            label="📄 Download Markdown Report (.md)",
            data=markdown_report,
            file_name=f"report_{selected_study.get('study_name', sid)[:20]}.md",
            mime="text/markdown",
            use_container_width=True,
        )
    with col_exp2:
        csv_data = pd.DataFrame(trials_data if trials_data else [selected_study]).to_csv(index=False)
        st.download_button(
            label="📊 Download CSV Data (.csv)",
            data=csv_data,
            file_name=f"data_{selected_study.get('study_name', sid)[:20]}.csv",
            mime="text/csv",
            use_container_width=True,
        )

    st.markdown("##### Report Preview:")
    st.code(markdown_report, language="markdown")
