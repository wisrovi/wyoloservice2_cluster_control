"""Cluster settings and account management view for Streamlit application."""

import streamlit as st
from frontend.api_client import ClusterApiClient
from frontend.styles import render_page_header
from frontend.views.settings_scheduler import (
    render_scheduler_settings,
    render_support_bundle_exporter,
)
from frontend.views.settings_webhooks import (
    render_housekeeping_settings,
    render_webhook_settings,
)


def render_settings_limits_and_pwd(api_client: ClusterApiClient, token: str) -> None:
    """Renders bulk limit adjustment and password change forms.

    Args:
        api_client: ClusterApiClient instance.
        token: Authentication token.

    Returns:
        None.
    """
    col_batch, col_account = st.columns(2, gap="large")

    with col_batch:
        with st.container(border=True):
            st.subheader("🌐 Bulk Limit Adjustment (Cluster-Wide)")
            st.caption("Apply a uniform MAX_GPU percentage to every invoker node in the cluster.")

            batch_gpu = st.slider("Global MAX_GPU for all nodes (%)", min_value=10, max_value=100, value=30, step=5)
            batch_ram = st.text_input("Default RAM for all nodes", value="16g")

            if st.button("🚀 Apply to Entire Cluster", type="primary"):
                try:
                    res = api_client.batch_update_limits(
                        token=token,
                        max_gpu_percent=float(batch_gpu),
                        max_ram=batch_ram,
                    )
                    st.success(res.get("message", "Limits applied to the cluster."))
                except Exception as be:
                    st.error(f"Bulk update failed: {be}")

    with col_account:
        with st.container(border=True):
            st.subheader("🔒 Change Password")
            st.caption(f"Current user: **{st.session_state.get('username', 'wisrovi')}**")

            with st.form("change_pwd_form"):
                current_pwd = st.text_input("Current Password", type="password")
                new_pwd = st.text_input("New Password", type="password")
                confirm_pwd = st.text_input("Confirm New Password", type="password")
                submit_pwd = st.form_submit_button("Update Password")

                if submit_pwd:
                    if not current_pwd or not new_pwd:
                        st.error("Please fill in all fields.")
                    elif new_pwd != confirm_pwd:
                        st.error("The new passwords do not match.")
                    elif len(new_pwd) < 6:
                        st.error("The new password must be at least 6 characters long.")
                    else:
                        try:
                            api_client.change_password(token, current_pwd, new_pwd)
                            st.success("✅ Password successfully updated in Redis.")
                        except Exception as ce:
                            st.error(f"Error: {ce}")


def render_settings(api_client: ClusterApiClient, token: str) -> None:
    """Renders global cluster batch controls and user account settings.

    Args:
        api_client: ClusterApiClient instance used for cluster requests.
        token: Authentication JWT token string.

    Returns:
        None.
    """
    render_page_header(
        title="Cluster Administration & System Settings",
        subtitle="Global resource quotas, Day/Night scheduling policies, webhook alerting channels, and support bundle exports.",
        badge_text="System Control",
    )

    render_settings_limits_and_pwd(api_client, token)

    st.markdown("---")
    render_webhook_settings(api_client, token)

    st.markdown("---")
    render_housekeeping_settings(api_client, token)

    st.markdown("---")
    render_scheduler_settings(api_client, token)

    st.markdown("---")
    render_support_bundle_exporter(api_client, token)
