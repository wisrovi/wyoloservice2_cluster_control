"""Main Streamlit entrypoint for NeuralForge Cluster Admin — VSCode Workbench Edition."""

from typing import List
import streamlit as st

from frontend.api_client import ClusterApiClient
from frontend.styles import (
    apply_custom_theme,
    render_vscode_breadcrumbs,
    render_vscode_menubar,
    render_vscode_statusbar,
)
from frontend.views.login_view import render_login
from frontend.workbench_config import (
    ACTIVITY_GROUPS,
    build_navigation_mappings,
)
from frontend.workbench_panel import render_bottom_panel
from frontend.workbench_router import dispatch_workbench_view

st.set_page_config(
    page_title="NeuralForge Cluster Admin [VSCode Workbench]",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

apply_custom_theme()
api_client = ClusterApiClient()

ALL_PAGES, PAGE_TO_CATEGORY, PAGE_TO_FILE = build_navigation_mappings()


def handle_navigate(page_name: str) -> None:
    """Navigates to the selected page and updates active category and tabs.

    Args:
        page_name: The destination page title string.

    Returns:
        None.
    """
    st.session_state["active_page"] = page_name
    st.session_state["activity_category"] = PAGE_TO_CATEGORY.get(page_name, "explorer")
    open_tabs: List[str] = st.session_state.setdefault("open_tabs", [])
    if page_name not in open_tabs:
        open_tabs.append(page_name)
    st.rerun()


def handle_toggle_panel() -> None:
    """Toggles the visibility state of the bottom terminal/output panel.

    Returns:
        None.
    """
    st.session_state["panel_expanded"] = not st.session_state.get("panel_expanded", False)
    st.rerun()


def handle_logout() -> None:
    """Logs out the current user session and clears authentication state.

    Returns:
        None.
    """
    st.session_state["authenticated"] = False
    st.session_state["token"] = None
    st.session_state["username"] = None
    st.rerun()


def render_tabs_bar(active_page: str, open_tabs: List[str]) -> None:
    """Renders the editor tabs bar representing open views.

    Args:
        active_page: The active view name.
        open_tabs: List of names of currently open tabs.

    Returns:
        None.
    """
    cols_tabs = st.columns(len(open_tabs) + 2)
    for idx, t_name in enumerate(open_tabs):
        with cols_tabs[idx]:
            is_active = (t_name == active_page)
            t_type = "primary" if is_active else "secondary"
            t_file = PAGE_TO_FILE.get(t_name, "tab")
            if st.button(
                f"{t_name.split()[0]} {t_file}",
                key=f"editor_tab_btn_{t_name}",
                type=t_type,
                use_container_width=True,
            ):
                st.session_state["active_page"] = t_name
                st.session_state["activity_category"] = PAGE_TO_CATEGORY.get(t_name, "explorer")
                st.rerun()

    with cols_tabs[-1]:
        is_expanded = st.session_state.get("panel_expanded", False)
        panel_label = "🔽 Panel" if is_expanded else "🔼 Panel"
        if st.button(panel_label, key="toggle_bottom_panel_btn", help="Toggle Output Panel"):
            handle_toggle_panel()


if not st.session_state.get("authenticated", False):
    render_login(api_client)
else:
    token = st.session_state.get("token", "")
    username = st.session_state.get("username", "admin")

    st.session_state.setdefault("activity_category", "explorer")
    st.session_state.setdefault("active_page", "📊 Operations Center")
    st.session_state.setdefault("open_tabs", [
        "📊 Operations Center",
        "⚙️ Nodes & Invokers",
        "🚀 Dispatch & Scheduler",
    ])
    st.session_state.setdefault("panel_expanded", False)

    active_page = st.session_state["active_page"]
    active_file = PAGE_TO_FILE.get(active_page, "workspace.file")
    active_category_key = PAGE_TO_CATEGORY.get(active_page, "explorer")
    active_category_title = ACTIVITY_GROUPS.get(active_category_key, {}).get("short_name", "Explorer")

    render_vscode_menubar(
        all_pages=ALL_PAGES,
        current_page=active_page,
        on_select_page=handle_navigate,
        on_toggle_panel=handle_toggle_panel,
        on_logout=handle_logout,
        cluster_name="production-cima",
        username=username,
    )

    render_tabs_bar(active_page, st.session_state["open_tabs"])

    render_vscode_breadcrumbs(category=active_category_title, view_name=active_page, file_name=active_file)

    dispatch_workbench_view(active_page, api_client, token)

    if st.session_state.get("panel_expanded", False):
        render_bottom_panel()

    try:
        overview_data = api_client.get_overview(token)
    except Exception:
        overview_data = {"total_gpus": 22, "active_nodes": 11, "total_nodes": 11}

    render_vscode_statusbar(overview_data)
