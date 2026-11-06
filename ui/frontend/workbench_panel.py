"""VSCode Workbench Collapsible Bottom Panel Component.

Renders terminal, output logs, and quick action controls in a docked panel.
"""

import streamlit as st
from frontend.styles import clean_html


def render_bottom_panel() -> None:
    """Renders the VSCode-styled collapsible bottom output panel.

    Returns:
        None.
    """
    st.markdown("<div style='margin-top: 1.5rem;'></div>", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(
            clean_html("""
            <div style="background: #252526; border-bottom: 1px solid #2B2B2B; padding: 4px 10px; margin: -0.8rem -0.8rem 0.6rem -0.8rem; display: flex; align-items: center; justify-content: space-between;">
                <div style="display: flex; align-items: center; gap: 14px; font-size: 0.75rem; font-weight: 700; color: #CCCCCC; text-transform: uppercase;">
                    <span style="color: #FFFFFF; border-bottom: 2px solid #007ACC; padding-bottom: 2px;">OUTPUT</span>
                    <span style="color: #858585; cursor: pointer;">TERMINAL</span>
                    <span style="color: #858585; cursor: pointer;">PROBLEMS (0)</span>
                    <span style="color: #858585; cursor: pointer;">DEBUG CONSOLE</span>
                </div>
                <span style="font-size: 0.7rem; color: #858585; font-family: monospace;">bash / cluster_admin_api:8001</span>
            </div>
            """),
            unsafe_allow_html=True,
        )

        col_logs, col_cmds = st.columns([4, 1])
        with col_logs:
            st.code(
                """[2026-10-22 08:24:10] [INFO] [API] GET /api/v1/cluster/overview - 200 OK (1.4ms)
[2026-10-22 08:24:10] [INFO] [CELERY] Broker heartbeat acknowledged: 11 worker invokers active
[2026-10-22 08:24:11] [INFO] [K8S] Dynamic Pod controller pinned to nodes: worker-cima0063p, worker-nas
[2026-10-22 08:24:12] [OK]   [SAMBA] Volume mounted at /wyolo/control_server/datasets (Healthy)
[2026-10-22 08:24:12] [INFO] [OPTUNA] Study state verified on optuna_db: 0 deadlocks detected
[2026-10-22 08:24:13] [READY] NeuralForge Cluster Admin Workbench ready for commands.""",
                language="bash",
            )
        with col_cmds:
            st.caption("⚡ **QUICK COMMANDS**")
            if st.button("🔄 Sync Health", use_container_width=True):
                st.rerun()
            if st.button("🧹 Clear Output", use_container_width=True):
                st.toast("Output console cleared.")
