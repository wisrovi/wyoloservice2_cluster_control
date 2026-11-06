"""Workload dispatch launcher and pre-flight validation component."""

from typing import Any
import streamlit as st


def render_preflight_expander(api_client: Any, token: str, dataset_path: str) -> None:
    """Renders pre-flight validation check expander for dataset.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.
        dataset_path: Path to dataset volume.

    Returns:
        None.
    """
    with st.expander("🔍 Dataset Pre-Flight Check & Validation", expanded=False):
        col_pf1, col_pf2 = st.columns([3, 1])
        with col_pf1:
            st.caption("Verifies data.yaml, class definitions (nc), and train/val split image counts before dispatch.")
        with col_pf2:
            check_ds = st.button("🔍 Validate Dataset", key="btn_validate_ds", use_container_width=True)

        if check_ds:
            try:
                insp = api_client.inspect_dataset(token, dataset_path)
                if insp.get("valid"):
                    st.success(f"✅ **Valid Dataset:** {insp.get('details')}")
                    c_a, c_b, c_c = st.columns(3)
                    with c_a:
                        st.metric("Detected Classes", insp.get("num_classes", 0))
                    with c_b:
                        st.metric("Train Images", insp.get("train_images_count", 0))
                    with c_c:
                        st.metric("Val Images", insp.get("val_images_count", 0))
                else:
                    st.warning(f"⚠️ **Incomplete Pre-Flight:** {insp.get('details')}")
            except Exception as de:
                st.error(f"Error inspecting dataset: {de}")


def render_smart_launcher(api_client: Any, token: str) -> None:
    """Renders the smart workload dispatcher and parameter configuration.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.container(border=True):
        st.subheader("⚡ Smart Training Launcher")
        st.caption("Configure model and dataset. Dispatch to a specific queue or let the system select the optimal node.")

        col_m1, col_m2, col_m3 = st.columns([1.5, 2.5, 1])
        with col_m1:
            model_options = [
                "yolov8n-cls.pt",
                "yolo26n-cls.pt",
                "yolov8s-cls.pt",
                "yolov8m-cls.pt",
                "yolov8x-cls.pt",
            ]
            selected_model = st.selectbox("YOLO Model", options=model_options, index=0, key="dispatch_model_sel")
        with col_m2:
            try:
                avail_datasets = api_client.list_available_datasets(token).get("datasets", [])
                ds_options = [d["path"] for d in avail_datasets] if avail_datasets else []
                if "/examples/colorball.v8i.multiclass/" not in ds_options:
                    ds_options = ["/examples/colorball.v8i.multiclass/"] + ds_options
            except Exception:
                ds_options = ["/examples/colorball.v8i.multiclass/"]

            dataset_path = st.text_input("Samba Dataset Path", value=ds_options[0], key="dispatch_dataset_input")
        with col_m3:
            epochs = st.number_input("Epochs", min_value=1, max_value=200, value=2, step=1, key="dispatch_epochs_input")

        render_preflight_expander(api_client, token, dataset_path)

        try:
            invokers_list = api_client.list_invokers(token)
            inv_options = ["wyolo_gpu_queue (Global Public Queue)"] + [f"{i['worker_ip']} ({i['hostname']})" for i in invokers_list]
        except Exception:
            inv_options = ["wyolo_gpu_queue (Global Public Queue)"]

        if "recommended_target" not in st.session_state:
            st.session_state["recommended_target"] = inv_options[0]

        col_smart, col_queue = st.columns([1.5, 2.5], gap="medium")
        with col_smart:
            st.write(" ")
            if st.button("🪄 Recommend Best Node", type="secondary", use_container_width=True):
                try:
                    rec = api_client.recommend_node(token, selected_model)
                    rec_ip = rec.get("target_ip")
                    rec_host = rec.get("hostname")
                    rec_reason = rec.get("reason", "")
                    rec_score = rec.get("score", 0)

                    match_found = False
                    for opt in inv_options:
                        if rec_ip in opt:
                            st.session_state["recommended_target"] = opt
                            match_found = True
                            break

                    if not match_found and rec_ip == "wyolo_gpu_queue":
                        st.session_state["recommended_target"] = inv_options[0]

                    st.toast(f"Recommended node: {rec_host} (Score: {rec_score:.0f})", icon="🪄")
                    st.info(f"💡 **Recommendation ({rec_host}):** {rec_reason}")
                except Exception as re:
                    st.warning(f"Could not compute a recommendation: {re}")

        col_target, col_prio = st.columns([2.5, 1.5])
        with col_target:
            target_selection = st.selectbox(
                "Target Node / Queue",
                options=inv_options,
                index=inv_options.index(st.session_state["recommended_target"]) if st.session_state["recommended_target"] in inv_options else 0,
                key="dispatch_target_queue_sel",
            )
        with col_prio:
            priority_label = st.selectbox(
                "Execution Priority",
                options=["⚡ NORMAL", "🔥 URGENT", "📦 BATCH"],
                index=0,
                key="dispatch_priority_sel",
            )
            priority_val = priority_label.split(" ")[-1]

        target_ip = None
        if "(" in target_selection:
            target_ip = target_selection.split(" ")[0].strip()

        try:
            eta = api_client.estimate_duration(token, selected_model, int(epochs), dataset_path)
            est_min = eta.get("estimated_duration_min", 0.0)
            rec_gpu = eta.get("recommended_gpu", "GPU")
            tput = eta.get("estimated_throughput_img_s", 0)
            st.info(f"⏱️ **Estimated Duration (ETA):** ~**{est_min:.1f} min** ({est_min/60:.2f}h) | Estimated throughput: ~{tput} img/s | Suggested GPU: `{rec_gpu}` | Priority: `{priority_val}`")
        except Exception:
            pass

        if st.button("🚀 Dispatch Training Now", type="primary", use_container_width=True):
            try:
                res = api_client.quick_launch_task(
                    token=token,
                    worker_ip=target_ip,
                    model=selected_model,
                    dataset=dataset_path,
                    epochs=int(epochs),
                    priority=priority_val,
                )
                study_created = res.get("data", {}).get("study_name", "New Study")
                target_q = res.get("data", {}).get("target_queue", "wyolo_gpu_queue")
                st.success(f"✅ Study '{study_created}' [{priority_val}] successfully dispatched to queue '{target_q}'!")
                st.rerun()
            except Exception as qe:
                st.error(f"Failed to dispatch study: {qe}")
