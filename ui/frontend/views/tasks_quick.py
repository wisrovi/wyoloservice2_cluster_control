"""Quick verification test launcher expander component."""

from typing import Any
import streamlit as st


def render_quick_launcher(api_client: Any, token: str) -> None:
    """Renders one-click verification training run launcher expander.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.expander("⚡ Quick Verification Test Launcher (1-Click Test)", expanded=False):
        st.write("Dispatch a minimal training run (1–5 epochs) to validate node connectivity, GPU, Samba, and MinIO.")
        col_q1, col_q2, col_q3, col_q4 = st.columns([1.5, 1.2, 2, 1])

        try:
            invokers_list = api_client.list_invokers(token)
            inv_options = ["wyolo_gpu_queue (Global Public Queue)"] + [f"{i['worker_ip']} ({i['hostname']})" for i in invokers_list]
        except Exception:
            inv_options = ["wyolo_gpu_queue (Global Public Queue)"]

        with col_q1:
            selected_dest = st.selectbox("Target Node / Queue", options=inv_options, key="tasks_quick_target_queue")
            target_ip = None
            if "(" in selected_dest:
                target_ip = selected_dest.split(" ")[0].strip()

        with col_q2:
            quick_model = st.selectbox("Base YOLO Model", options=["yolov8n-cls.pt", "yolo26n-cls.pt", "yolov8s-cls.pt"], key="tasks_quick_model_sel")

        with col_q3:
            quick_dataset = st.text_input("Dataset Path (Samba)", value="/examples/colorball.v8i.multiclass/", key="tasks_quick_data_input")

        with col_q4:
            quick_epochs = st.number_input("Epochs", min_value=1, max_value=5, value=1, step=1, key="tasks_quick_epochs_input")

        try:
            eta_res = api_client.estimate_duration(
                token=token,
                model=quick_model,
                epochs=int(quick_epochs),
                dataset=quick_dataset,
            )
            est_min = eta_res.get("estimated_duration_min", 0.0)
            rec_gpu = eta_res.get("recommended_gpu", "GPU")
            throughput = eta_res.get("estimated_throughput_img_s", 0)
            st.info(f"⏱️ **Estimated Duration (ETA):** ~**{est_min:.1f} min** ({est_min/60:.2f}h) | Throughput: ~{throughput} img/s | GPU: `{rec_gpu}`")
        except Exception as ee:
            st.warning(f"Could not estimate duration: {ee}")

        if st.button("🚀 Dispatch Test Now", type="primary", use_container_width=True, key="tasks_btn_dispatch"):
            try:
                res = api_client.quick_launch_task(
                    token=token,
                    worker_ip=target_ip,
                    model=quick_model,
                    dataset=quick_dataset,
                    epochs=int(quick_epochs),
                )
                st.success(f"✅ Test '{res['data']['study_name']}' sent to queue '{res['data']['target_queue']}'!")
                st.rerun()
            except Exception as qe:
                st.error(f"Failed to dispatch test: {qe}")
