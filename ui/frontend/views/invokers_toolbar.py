"""Toolbar, search filters, and batch controls for invoker nodes."""

from typing import Any, Dict, List, Tuple
import re
import pandas as pd
import streamlit as st


def get_invoker_sort_key(node: Dict[str, Any], sort_by: str) -> Any:
    """Computes sort key for an invoker node based on the selected sorting criterion.

    Args:
        node: Invoker node dictionary.
        sort_by: Sorting criterion string.

    Returns:
        Any: Sorting key value.
    """
    if sort_by == "Hostname":
        return node.get("hostname", "")
    if sort_by == "Most VRAM":
        v_str = str(node.get("physical", {}).get("gpu_memory_total", ""))
        m = re.search(r"(\d+)", v_str)
        return -(int(m.group(1)) if m else 0)
    if sort_by == "Most CPU":
        c_str = str(node.get("physical", {}).get("cpu_cores", "0"))
        return -(float(c_str) if c_str.replace(".", "", 1).isdigit() else 0.0)
    return node.get("worker_ip", "")


def render_filter_toolbar(invokers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Renders node search filters and returns the filtered list of invokers.

    Args:
        invokers: Full list of invoker node dictionaries.

    Returns:
        List of filtered invoker node dictionaries.
    """
    st.markdown("#### 🔍 Node Filters & Search")

    col_s1, col_s2 = st.columns([2, 2])
    with col_s1:
        search_query = st.text_input(
            "Text search",
            value="",
            placeholder="Search by IP, hostname, or GPU...",
            key="inv_search_input",
            label_visibility="collapsed",
        ).strip().lower()

    with col_s2:
        status_pill = st.radio(
            "Filter by status:",
            options=["🔘 All", "🟢 Active Only", "⏸️ Paused Only", "🛡️ Draining"],
            horizontal=True,
            key="inv_status_pill",
            label_visibility="collapsed",
        )

    all_gpus = sorted(list({inv.get("physical", {}).get("gpu_model", "Unknown") for inv in invokers if inv.get("physical", {}).get("gpu_model")}))
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        sel_gpu = st.selectbox("GPU Model", options=["All GPUs"] + all_gpus, key="inv_gpu_filter")
    with col_f2:
        sel_vram = st.selectbox("Minimum VRAM", options=["Any", "≥ 8 GB", "≥ 12 GB", "≥ 24 GB"], key="inv_vram_filter")
    with col_f3:
        sort_by = st.selectbox(
            "Sort nodes by",
            options=["IP (Ascending)", "Hostname", "Most VRAM", "Most RAM", "Most CPU"],
            key="inv_sort_filter",
        )

    filtered = invokers
    if status_pill == "🟢 Active Only":
        filtered = [i for i in filtered if i.get("pause_state") == "active"]
    elif status_pill == "⏸️ Paused Only":
        filtered = [i for i in filtered if "pause" in i.get("pause_state", "")]
    elif status_pill == "🛡️ Draining":
        filtered = [i for i in filtered if i.get("pause_state") == "draining"]

    if sel_gpu != "All GPUs":
        filtered = [i for i in filtered if i.get("physical", {}).get("gpu_model") == sel_gpu]

    if sel_vram != "Any":
        min_gb = 8.0 if "8" in sel_vram else (12.0 if "12" in sel_vram else 24.0)
        vram_matched = []
        for i in filtered:
            v_str = str(i.get("physical", {}).get("gpu_memory_total", ""))
            m_gb = re.search(r"(\d+(\.\d+)?)\s*gb", v_str.lower())
            m_mib = re.search(r"(\d+)\s*mib", v_str.lower())
            gb_val = float(m_gb.group(1)) if m_gb else (float(m_mib.group(1)) / 1024.0 if m_mib else 0.0)
            if gb_val >= min_gb:
                vram_matched.append(i)
        filtered = vram_matched

    if search_query:
        filtered = [
            i for i in filtered
            if search_query in i.get("worker_ip", "").lower()
            or search_query in i.get("hostname", "").lower()
            or search_query in i.get("physical", {}).get("gpu_model", "").lower()
        ]

    return sorted(filtered, key=lambda node: get_invoker_sort_key(node, sort_by))


def render_batch_actions(filtered: List[Dict[str, Any]], total_count: int, api_client: Any, token: str) -> None:
    """Renders batch pause/resume buttons for visible nodes.

    Args:
        filtered: Filtered invoker nodes.
        total_count: Total count of invoker nodes.
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    col_cnt, col_b1, col_b2, col_b3, col_b4 = st.columns([2, 1, 1, 0.8, 1.2])
    with col_cnt:
        st.write(f"Showing **{len(filtered)}** of **{total_count}** invoker nodes.")
    with col_b1:
        if st.button("⏸️ Pause 4h", help="Pause visible nodes for 4 hours"):
            for f_inv in filtered:
                try:
                    api_client.set_pause(token, f_inv["worker_ip"], action="pause", mode="temporal", hours=4.0)
                except Exception:
                    pass
            st.success(f"Paused {len(filtered)} nodes.")
            st.rerun()
    with col_b2:
        if st.button("▶️ Resume All", help="Resume task consumption on all listed nodes"):
            for f_inv in filtered:
                try:
                    api_client.set_pause(token, f_inv["worker_ip"], action="resume")
                except Exception:
                    pass
            st.success(f"Resumed {len(filtered)} nodes.")
            st.rerun()
    with col_b3:
        batch_until_t = st.text_input("Batch time", value="18:30", key="batch_until_time", label_visibility="collapsed", placeholder="18:30")
    with col_b4:
        if st.button("⏰ Batch Pause", help="Pause visible nodes until given time"):
            for f_inv in filtered:
                try:
                    api_client.set_pause(token, f_inv["worker_ip"], action="pause", mode="temporal", until_time=batch_until_t.strip())
                except Exception:
                    pass
            st.success(f"Paused {len(filtered)} nodes until {batch_until_t.strip()}.")
            st.rerun()


def render_image_sync_section(api_client: Any, token: str) -> None:
    """Renders cluster docker/k8s image synchronization and broadcast pull expander.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.expander("📦 Cluster Docker/K8s Image Synchronization & Broadcast Pull", expanded=False):
        st.caption("Verifies image versions deployed across invoker nodes and triggers simultaneous pull broadcast (excluding the NAS manager).")
        col_img1, col_img2 = st.columns([3, 1])
        with col_img1:
            target_pull_img = st.text_input(
                "Target Docker Image",
                value="wisrovi/train_service:worker_executor_v1.0.0",
                key="input_target_pull_img",
            )
        with col_img2:
            st.write(" ")
            btn_broadcast = st.button("🚀 Broadcast Pull", key="btn_broadcast_pull", type="primary", use_container_width=True)

        if btn_broadcast:
            try:
                b_res = api_client.trigger_broadcast_docker_pull(token, target_image=target_pull_img)
                st.success(b_res.get("message", "Broadcast pull dispatched"))
                st.rerun()
            except Exception as be:
                st.error(f"Error in broadcast pull: {be}")

        try:
            img_status = api_client.get_cluster_images_status(token, target_image=target_pull_img)
            col_is1, col_is2 = st.columns(2)
            with col_is1:
                st.metric("Synchronized Nodes", f"{img_status.get('synchronized_nodes', 0)} / {img_status.get('total_nodes', 0)}")
            with col_is2:
                st.metric("Expected Tag", img_status.get("latest_tag", "latest"))

            nodes_data = img_status.get("nodes", [])
            if nodes_data:
                st.dataframe(pd.DataFrame(nodes_data), use_container_width=True, hide_index=True)
        except Exception as ie:
            st.caption(f"Could not load image synchronization status: {ie}")
