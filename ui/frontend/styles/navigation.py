"""Navigation and menu components for NeuralForge Cluster Control Streamlit UI."""

from typing import Any, Callable, Dict, List, Optional
import streamlit as st

__version__ = "3.2.7"


def clean_html(html_str: str) -> str:
    """Strips leading and trailing whitespace from every line of HTML.

    Args:
        html_str: Raw multiline HTML string.

    Returns:
        Clean stripped HTML string.
    """
    return "\n".join(line.strip() for line in html_str.strip().splitlines())


def render_vscode_titlebar(
    cluster_name: str = "production-cima",
    active_view: str = "Operations Center",
    username: str = "admin",
) -> None:
    """Backward compatibility stub; titlebar is integrated in menubar.

    Args:
        cluster_name: Target cluster identifier.
        active_view: Active view name.
        username: Current operator user name.

    Returns:
        None.
    """
    pass


def render_vscode_menubar(
    all_pages: List[str],
    current_page: str,
    on_select_page: Callable[[str], None],
    on_toggle_panel: Callable[[], None],
    on_logout: Callable[[], None],
    cluster_name: str = "production-cima",
    username: str = "admin",
) -> None:
    """Renders the authentic VSCode Top Bar menu and command center.

    Args:
        all_pages: List of all navigable page view names.
        current_page: Name of currently active page.
        on_select_page: Callback invoked when page selected.
        on_toggle_panel: Callback invoked when bottom panel toggled.
        on_logout: Callback invoked when operator logs out.
        cluster_name: Human readable cluster deployment name.
        username: Authenticated username string.

    Returns:
        None.
    """
    col_logo, col_file, col_edit, col_view, col_run, col_term, col_help, col_search, col_user = st.columns(
        [1.6, 0.85, 0.8, 0.75, 0.95, 0.95, 0.8, 3.8, 2.2],
        gap="small",
    )

    with col_logo:
        st.markdown(
            clean_html(f"""
            <div style="display: flex; align-items: center; gap: 8px; padding-top: 3px;">
                <span style="font-size: 1.15rem;">🧠</span>
                <div style="display: flex; align-items: baseline; gap: 5px;">
                    <span style="font-size: 0.88rem; font-weight: 800; color: #FFFFFF; letter-spacing: -0.01em;">NeuralForge</span>
                    <span style="font-size: 0.65rem; color: #007ACC; font-weight: 700; background: rgba(0,122,204,0.15); padding: 1px 4px; border-radius: 2px;">v{__version__}</span>
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with col_file:
        with st.popover("File"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>File</div>", unsafe_allow_html=True)
            if st.button("🚀 New Workload Dispatch", key="m_file_disp", use_container_width=True):
                on_select_page("🚀 Dispatch & Scheduler")
            if st.button("📁 Explore Volumes (Samba / S3)", key="m_file_stor", use_container_width=True):
                on_select_page("📁 Storage & Volumes")
            if st.button("🔄 Refresh Cluster Telemetry", key="m_file_reload", use_container_width=True):
                st.rerun()
            st.divider()
            if st.button("🚪 Sign Out", key="m_file_out", use_container_width=True):
                on_logout()

    with col_edit:
        with st.popover("Edit"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>Edit</div>", unsafe_allow_html=True)
            if st.button("⚙️ Cluster Settings", key="m_edit_cfg", use_container_width=True):
                on_select_page("🛠️ Maintenance & Settings")
            if st.button("📋 Copy API URL (:8001)", key="m_edit_cp", use_container_width=True):
                st.toast("API URL: http://localhost:8001")
            if st.button("🔒 Manage Roles & RBAC", key="m_edit_rbac", use_container_width=True):
                on_select_page("📜 Audit & Security")

    with col_view:
        with st.popover("View"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>Cluster Views</div>", unsafe_allow_html=True)
            for page in all_pages:
                is_active = (page == current_page)
                prefix = "● " if is_active else "  "
                if st.button(f"{prefix}{page}", key=f"m_view_{page}", use_container_width=True):
                    on_select_page(page)
            st.divider()
            if st.button("🔼 Toggle Bottom Panel (Terminal)", key="m_view_pnl", use_container_width=True):
                on_toggle_panel()

    with col_run:
        with st.popover("Run"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>Run</div>", unsafe_allow_html=True)
            if st.button("🚀 Dispatch Training Job", key="m_run_tr", use_container_width=True):
                on_select_page("🚀 Dispatch & Scheduler")
            if st.button("🔄 Broadcast Docker Pull", key="m_run_dp", use_container_width=True):
                on_select_page("⚙️ Nodes & Invokers")
            if st.button("🏆 Launch GPU Benchmark", key="m_run_bm", use_container_width=True):
                on_select_page("🏆 GPU Benchmarks")

    with col_term:
        with st.popover("Terminal"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>Terminal & Console</div>", unsafe_allow_html=True)
            if st.button("💻 Toggle Bottom Panel", key="m_term_tgl", use_container_width=True):
                on_toggle_panel()
            if st.button("📋 Celery Queues Monitor", key="m_term_clry", use_container_width=True):
                on_select_page("📋 Tasks & Queues Monitor")
            if st.button("🧹 Clear Output Console", key="m_term_clr", use_container_width=True):
                st.toast("Console cleared")

    with col_help:
        with st.popover("Help"):
            st.markdown("<div style='font-size: 0.68rem; color: #858585; font-weight: 700; text-transform: uppercase; margin-bottom: 4px; padding: 2px 8px;'>Help & Resources</div>", unsafe_allow_html=True)
            if st.button("📖 Architecture Map (PROJECT_MAP.md)", key="m_hlp_map", use_container_width=True):
                st.toast("Architecture: 11 Repositories, 22 GPUs, Celery & Docker Worker")
            if st.button("🌐 FastAPI Swagger Documentation", key="m_hlp_swg", use_container_width=True):
                st.toast("Swagger UI available at http://localhost:8001/docs")
            st.markdown(f"<div style='font-size: 0.7rem; color: #858585; margin-top: 6px; padding: 2px 8px;'>NeuralForge Cluster Admin v{__version__}<br>VSCode Workbench Edition</div>", unsafe_allow_html=True)

    with col_search:
        st.markdown(
            clean_html(f"""
            <div style="background: #2D2D2D; border: 1px solid #3C3C3C; border-radius: 4px; padding: 3px 10px; display: flex; align-items: center; justify-content: space-between; color: #CCCCCC; font-size: 0.76rem; height: 28px; margin-top: 1px;">
                <div style="display: flex; align-items: center; gap: 6px; overflow: hidden; white-space: nowrap;">
                    <span style="color: #858585;">🔍</span>
                    <span style="color: #BBBBBB; font-weight: 500;">{cluster_name} &gt; {current_page}</span>
                </div>
                <span style="background: #1E1E1E; border: 1px solid #3C3C3C; border-radius: 2px; padding: 0 4px; font-size: 0.62rem; color: #858585; font-family: monospace;">Ctrl+P</span>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with col_user:
        st.markdown(
            clean_html(f"""
            <div style="display: flex; align-items: center; justify-content: flex-end; gap: 8px; height: 28px; padding-top: 2px;">
                <span style="background: rgba(16,185,129,0.15); color: #10B981; border: 1px solid rgba(16,185,129,0.3); font-size: 0.66rem; font-weight: 700; padding: 1px 6px; border-radius: 3px;">
                    ● 22 GPUs
                </span>
                <div style="display: flex; align-items: center; gap: 4px; font-size: 0.74rem; color: #CCCCCC;">
                    <span style="background: #007ACC; color: #FFFFFF; font-weight: 700; width: 18px; height: 18px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.65rem;">
                        {username[:1].upper() if username else 'A'}
                    </span>
                    <span style="font-weight: 600;">{username}</span>
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='border-bottom: 1px solid #2B2B2B; margin: 4px -1rem 10px -1rem;'></div>", unsafe_allow_html=True)
