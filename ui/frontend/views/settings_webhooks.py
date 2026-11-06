"""Webhook notifications and Redis housekeeping settings components."""

from typing import Any
import streamlit as st


def render_webhook_settings(api_client: Any, token: str) -> None:
    """Renders webhook alerting and notification channel configuration.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.container(border=True):
        st.subheader("🔔 Webhook Notifications (Discord / Slack / Telegram)")
        st.caption("Receive automatic alerts on external channels when a node fails, goes offline, or a training run finishes.")

        try:
            current_wh = api_client.get_webhook_config(token)
        except Exception:
            current_wh = {"webhook_url": "", "enabled": False}

        col_wh1, col_wh2 = st.columns([3, 1], gap="medium")
        with col_wh1:
            wh_url = st.text_input(
                "Webhook URL (Discord / Slack / Telegram HTTP POST)",
                value=current_wh.get("webhook_url", ""),
                placeholder="https://discord.com/api/webhooks/... or https://hooks.slack.com/services/...",
            )
            wh_enabled = st.checkbox(
                "Enable automatic cluster event alerts",
                value=current_wh.get("enabled", False),
            )
        with col_wh2:
            st.write(" ")
            st.write(" ")
            if st.button("💾 Save Webhook", type="primary", use_container_width=True):
                try:
                    res = api_client.save_webhook_config(token, webhook_url=wh_url, enabled=wh_enabled)
                    st.success(res.get("message", "Webhook configuration saved successfully."))
                except Exception as we:
                    st.error(f"Failed to save webhook: {we}")

            if st.button("🔔 Send Test Notification", use_container_width=True):
                try:
                    res_test = api_client.test_webhook(token)
                    st.info(res_test.get("message", "Test notification sent."))
                except Exception as te:
                    st.error(f"Webhook test failed: {te}")

            if st.button("⚡ Run Watchdog & Alert Now", use_container_width=True, help="Scan cluster health and alert on failures"):
                try:
                    res_wd = api_client.trigger_watchdog_alert(token)
                    alerts = res_wd.get("alerts_detected", [])
                    if alerts:
                        st.warning(f"⚠️ Alerts detected ({len(alerts)}): {'; '.join(alerts)}")
                        if res_wd.get("webhook_sent"):
                            st.success("Notification sent to the configured webhook.")
                    else:
                        st.success("🟢 Cluster fully healthy. No pending alerts.")
                except Exception as wde:
                    st.error(f"Watchdog run failed: {wde}")

            rich_event = st.selectbox(
                "Rich Embed Event Type",
                options=["study_completed", "pod_evicted", "queue_stall"],
                key="sel_rich_webhook_event",
            )
            if st.button("🎨 Test Rich Embed Alert", use_container_width=True):
                try:
                    rich_res = api_client.test_rich_webhook(token, event_type=rich_event, webhook_url=wh_url)
                    st.success(f"✅ {rich_res.get('message', 'Rich webhook sent.')}")
                except Exception as rhe:
                    st.error(f"Rich webhook test failed: {rhe}")


def render_housekeeping_settings(api_client: Any, token: str) -> None:
    """Renders Redis maintenance and housekeeping assistant.

    Args:
        api_client: ClusterApiClient instance.
        token: Current authentication token.

    Returns:
        None.
    """
    with st.container(border=True):
        st.subheader("🧹 Redis Cleanup & Maintenance (Cluster Housekeeping)")
        st.caption("Inspect and purge failed or cancelled studies and stale temporary keys to optimize Redis memory usage.")

        try:
            hk_preview = api_client.get_housekeeping_preview(token)
            stale_count = hk_preview.get("stale_failed_studies_count", 0)
            stale_ids = hk_preview.get("stale_study_ids", [])
            mem_human = hk_preview.get("redis_memory_human", "N/A")
            reclaimed_kb = hk_preview.get("estimated_reclaimed_kb", 0)

            col_hk1, col_hk2, col_hk3 = st.columns([1.5, 1.5, 2], gap="medium")
            with col_hk1:
                st.metric(label="💾 Memory in Use (Redis)", value=mem_human)
            with col_hk2:
                st.metric(
                    label="🗑️ Stale Studies Detected",
                    value=stale_count,
                    delta=f"~{reclaimed_kb} KB reclaimable",
                    delta_color="inverse" if stale_count > 0 else "off",
                )
            with col_hk3:
                st.write(" ")
                if st.button("🧹 Purge Stale Studies Now", type="secondary", use_container_width=True, disabled=(stale_count == 0)):
                    try:
                        res_purge = api_client.purge_housekeeping(token)
                        st.success(res_purge.get("message", "Purge completed."))
                        st.rerun()
                    except Exception as pe:
                        st.error(f"Purge failed: {pe}")

            if stale_ids:
                with st.expander(f"View the {len(stale_ids)} studies flagged for cleanup"):
                    for sid in stale_ids:
                        st.write(f"• `{sid}` (failed / cancelled)")
        except Exception as he:
            st.caption(f"Could not load the maintenance assistant: {he}")
