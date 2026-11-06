"""Day/Night automated scheduling policy and support bundle exporter."""

import json
from typing import Any
import streamlit as st


def render_scheduler_settings(api_client: Any, token: str) -> None:
    """Renders Day/Night automated scheduler policy configuration.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.container(border=True):
        st.subheader("⏰ Day / Night Automated Scheduler Policy")
        st.caption("Configures automated time-based resource limiting: quiet profile during office hours (09:00–18:30) and maximum power during nights and weekends.")

        try:
            sched_status = api_client.get_scheduler_policy(token)
            policy = sched_status.get("policy", {})
            curr_mode = sched_status.get("current_mode", "disabled")
            desc = sched_status.get("active_profile_description", "")
            srv_time = sched_status.get("server_time", "")

            st.info(f"🕒 **Server Time:** `{srv_time}` | **Active Profile:** `{curr_mode.upper()}`\n\n📌 *{desc}*")

            col_sch1, col_sch2, col_sch3 = st.columns(3)
            with col_sch1:
                en_sched = st.checkbox("Enable Scheduler Policy", value=policy.get("enabled", True), key="chk_sched_enabled")
                wk_full = st.checkbox("Full Throttle on Weekends", value=policy.get("weekend_full_throttle", True), key="chk_sched_wk")
            with col_sch2:
                off_start = st.number_input("Office Hours Start", min_value=0, max_value=23, value=policy.get("office_start_hour", 9), key="num_off_start")
                off_end = st.number_input("Office Hours End", min_value=0, max_value=23, value=policy.get("office_end_hour", 18), key="num_off_end")
            with col_sch3:
                off_gpu = st.slider("Office MAX_GPU Limit (%)", min_value=10, max_value=100, value=int(policy.get("office_max_gpu_percent", 25.0)), step=5, key="sld_off_gpu")
                night_gpu = st.slider("Night MAX_GPU Limit (%)", min_value=10, max_value=100, value=int(policy.get("night_max_gpu_percent", 90.0)), step=5, key="sld_night_gpu")

            col_act1, col_act2 = st.columns(2)
            with col_act1:
                if st.button("💾 Save Scheduler Policy", type="primary", use_container_width=True):
                    try:
                        new_policy = {
                            "enabled": en_sched,
                            "office_start_hour": int(off_start),
                            "office_end_hour": int(off_end),
                            "office_max_gpu_percent": float(off_gpu),
                            "night_max_gpu_percent": float(night_gpu),
                            "weekend_full_throttle": wk_full,
                            "target_worker_ips": policy.get("target_worker_ips", []),
                        }
                        api_client.set_scheduler_policy(token, new_policy)
                        st.success("✅ Scheduler policy saved to Redis.")
                        st.rerun()
                    except Exception as s_err:
                        st.error(f"Error saving policy: {s_err}")
            with col_act2:
                if st.button("⚡ Apply Active Profile to Cluster Now", use_container_width=True):
                    try:
                        app_res = api_client.apply_scheduler_policy(token)
                        st.success(f"✅ {app_res.get('message', 'Profile applied successfully.')}")
                        st.rerun()
                    except Exception as a_err:
                        st.error(f"Error applying policy: {a_err}")
        except Exception as sc_err:
            st.caption(f"Could not load scheduler policy: {sc_err}")


def render_support_bundle_exporter(api_client: Any, token: str) -> None:
    """Renders one-click diagnostic support bundle exporter.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.container(border=True):
        st.subheader("📦 Diagnostic Support Bundle Exporter (1-Click Black Box)")
        st.caption("Exports an exhaustive JSON snapshot containing cluster state, node conditions, queues, metrics, and audit trails for offline debugging.")

        try:
            col_bnd1, col_bnd2 = st.columns([3, 1])
            with col_bnd1:
                st.write("Generates a unified diagnostic report with audit logs, invokers, DLQ entries, and telemetry from active workloads.")
            with col_bnd2:
                if st.button("📥 Generate Support Bundle", key="btn_gen_support_bundle", type="primary", use_container_width=True):
                    bundle = api_client.get_support_bundle(token)
                    bundle_json = json.dumps(bundle, indent=2)
                    st.download_button(
                        label="💾 Download JSON",
                        data=bundle_json,
                        file_name=f"{bundle.get('bundle_id', 'support-bundle')}.json",
                        mime="application/json",
                        use_container_width=True,
                    )
                    st.success(f"✅ Support bundle `{bundle.get('bundle_id')}` generated.")
        except Exception as b_err:
            st.caption(f"Error generating support bundle: {b_err}")
