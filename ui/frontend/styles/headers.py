"""Header, breadcrumb, telemetry ribbon, and statusbar components for Streamlit UI."""

from typing import Any, Dict, Optional
import streamlit as st

from .navigation import clean_html

__version__ = "3.2.6"


def render_vscode_breadcrumbs(category: str, view_name: str, file_name: str) -> None:
    """Renders the VSCode Breadcrumbs trail directly below the editor tabs.

    Args:
        category: High level category of the active view.
        view_name: User friendly view name.
        file_name: Symbolic file representation.

    Returns:
        None.
    """
    html = f"""
    <div style="background: #1E1E1E; border-bottom: 1px solid #2B2B2B; padding: 3px 12px; margin-bottom: 1rem; display: flex; align-items: center; gap: 6px; font-size: 0.76rem; color: #858585; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;">
        <span style="color: #6E7681;">neuralforge-cluster</span>
        <span>›</span>
        <span style="color: #8B949E;">{category.lower()}</span>
        <span>›</span>
        <span style="color: #007ACC; font-weight: 600;">{file_name}</span>
        <span>›</span>
        <span style="color: #E2E8F0; font-weight: 500;">{view_name}</span>
    </div>
    """
    st.markdown(clean_html(html), unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str,
    badge_text: Optional[str] = None,
    badge_color: str = "#007ACC",
) -> None:
    """Renders a sleek VSCode-styled section header.

    Args:
        title: Main page heading.
        subtitle: Contextual descriptive subtitle.
        badge_text: Optional badge tag text.
        badge_color: Hex color for badge text and outline.

    Returns:
        None.
    """
    badge = badge_text if badge_text is not None else f"VSCode v{__version__}"
    html = f"""
    <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 1.2rem; padding-bottom: 0.6rem; border-bottom: 1px solid #2B2B2B;">
        <div>
            <div style="display: flex; align-items: center; gap: 8px;">
                <h2 style="font-size: 1.7rem; font-weight: 700; margin: 0; color: #FFFFFF; letter-spacing: -0.01em;">{title}</h2>
                <span style="background: rgba(0, 122, 204, 0.15); color: {badge_color}; border: 1px solid rgba(0, 122, 204, 0.35); font-size: 0.7rem; font-weight: 700; padding: 2px 7px; border-radius: 4px; text-transform: uppercase;">
                    {badge}
                </span>
            </div>
            <p style="color: #858585; font-size: 0.88rem; margin: 3px 0 0 0;">{subtitle}</p>
        </div>
        <div style="display: flex; align-items: center; gap: 6px; background: #252526; padding: 4px 10px; border-radius: 4px; border: 1px solid #2B2B2B;">
            <span class="pulse-dot pulse-green"></span>
            <span style="font-size: 0.72rem; font-weight: 600; color: #10B981; letter-spacing: 0.03em;">SYSTEM NOMINAL</span>
        </div>
    </div>
    """
    st.markdown(clean_html(html), unsafe_allow_html=True)


def render_cluster_pulse_bar(
    overview: Dict[str, Any], health: Optional[Dict[str, Any]] = None
) -> None:
    """Renders the VSCode-styled telemetry ribbon.

    Args:
        overview: Overview metrics dictionary.
        health: Watchdog health metrics dictionary.

    Returns:
        None.
    """
    total_nodes = overview.get("total_nodes", 0)
    active_nodes = overview.get("active_nodes", 0)
    total_gpus = overview.get("total_gpus", 0)
    active_trials = overview.get("active_trials_count", 0)

    redis_status = health.get("redis_status", "healthy") if health else "healthy"
    latency = health.get("redis_latency_ms", 1.2) if health else 1.2
    samba_status = health.get("storage_samba", "healthy") if health else "healthy"
    minio_status = health.get("storage_minio", "healthy") if health else "healthy"

    r_color = "#10B981" if redis_status == "healthy" else "#F14C4C"
    s_color = "#10B981" if samba_status == "healthy" else "#CCA700"
    m_color = "#10B981" if minio_status == "healthy" else "#CCA700"

    html = f"""
    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px; margin-bottom: 1.2rem;">
        <div style="background: #252526; border: 1px solid #2B2B2B; border-radius: 4px; padding: 8px 12px;">
            <div style="font-size: 0.7rem; color: #858585; font-weight: 700; text-transform: uppercase;">Node Allocation</div>
            <div style="font-family: var(--vscode-font-code); font-size: 1.15rem; font-weight: 700; color: #FFFFFF; margin-top: 2px;">
                <span style="color: #60A5FA;">{active_nodes}</span> / {total_nodes} <span style="font-size: 0.72rem; color: #858585; font-weight: normal;">Online</span>
            </div>
        </div>
        <div style="background: #252526; border: 1px solid #2B2B2B; border-radius: 4px; padding: 8px 12px;">
            <div style="font-size: 0.7rem; color: #858585; font-weight: 700; text-transform: uppercase;">Compute Fabric</div>
            <div style="font-family: var(--vscode-font-code); font-size: 1.15rem; font-weight: 700; color: #FFFFFF; margin-top: 2px;">
                <span style="color: #34D399;">{total_gpus}</span> GPUs <span style="font-size: 0.72rem; color: #858585; font-weight: normal;">Pool</span>
            </div>
        </div>
        <div style="background: #252526; border: 1px solid #2B2B2B; border-radius: 4px; padding: 8px 12px;">
            <div style="font-size: 0.7rem; color: #858585; font-weight: 700; text-transform: uppercase;">Active Workloads</div>
            <div style="font-family: var(--vscode-font-code); font-size: 1.15rem; font-weight: 700; color: #FFFFFF; margin-top: 2px;">
                <span style="color: #A78BFA;">{active_trials}</span> Trials <span style="font-size: 0.72rem; color: #858585; font-weight: normal;">Running</span>
            </div>
        </div>
        <div style="background: #252526; border: 1px solid #2B2B2B; border-radius: 4px; padding: 8px 12px;">
            <div style="font-size: 0.7rem; color: #858585; font-weight: 700; text-transform: uppercase;">Broker Latency</div>
            <div style="font-family: var(--vscode-font-code); font-size: 1.15rem; font-weight: 700; color: {r_color}; margin-top: 2px;">
                {latency:.1f} ms <span style="font-size: 0.72rem; color: #858585; font-weight: normal;">Redis</span>
            </div>
        </div>
        <div style="background: #252526; border: 1px solid #2B2B2B; border-radius: 4px; padding: 8px 12px;">
            <div style="font-size: 0.7rem; color: #858585; font-weight: 700; text-transform: uppercase;">Storage Fabrics</div>
            <div style="font-family: var(--vscode-font-code); font-size: 0.82rem; font-weight: 600; margin-top: 4px;">
                <span style="color: {s_color};">● Samba</span> &nbsp;|&nbsp; <span style="color: {m_color};">● MinIO</span>
            </div>
        </div>
    </div>
    """
    st.markdown(clean_html(html), unsafe_allow_html=True)


def render_vscode_statusbar(
    overview: Dict[str, Any], health: Optional[Dict[str, Any]] = None
) -> None:
    """Renders the authentic VSCode blue bottom Status Bar.

    Args:
        overview: Overview metrics dictionary.
        health: Watchdog health metrics dictionary.

    Returns:
        None.
    """
    total_gpus = overview.get("total_gpus", 22)
    active_nodes = overview.get("active_nodes", 11)
    total_nodes = overview.get("total_nodes", 11)

    html = f"""
    <div style="position: fixed; bottom: 0; left: 0; right: 0; height: 24px; background: #007ACC; color: #FFFFFF; display: flex; align-items: center; justify-content: space-between; padding: 0 12px; font-size: 0.74rem; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; z-index: 999999; box-shadow: 0 -1px 4px rgba(0,0,0,0.3); user-select: none;">
        <div style="display: flex; align-items: center; gap: 14px;">
            <div style="display: flex; align-items: center; gap: 4px; font-weight: 600;">
                <span>⑂</span>
                <span>main*</span>
            </div>
            <div style="display: flex; align-items: center; gap: 4px;">
                <span>🔄</span>
                <span>Synced (0↓ 0↑)</span>
            </div>
            <div style="display: flex; align-items: center; gap: 6px;">
                <span>⨂ 0</span>
                <span>⚠ 0</span>
            </div>
            <div style="display: flex; align-items: center; gap: 4px;">
                <span>⚡</span>
                <span>{total_gpus} GPUs Online</span>
            </div>
            <div style="display: flex; align-items: center; gap: 4px;">
                <span>🟢</span>
                <span>{active_nodes}/{total_nodes} Nodes Healthy</span>
            </div>
        </div>
        <div style="display: flex; align-items: center; gap: 14px;">
            <span>API: 8001</span>
            <span>FastAPI v{__version__}</span>
            <span>Spaces: 4</span>
            <span>UTF-8</span>
            <span>Python 3.10</span>
            <span style="cursor: pointer;">🔔</span>
        </div>
    </div>
    """
    st.markdown(clean_html(html), unsafe_allow_html=True)
