"""Modular UI styling and navigation components package."""

from .headers import (
    render_cluster_pulse_bar,
    render_page_header,
    render_vscode_breadcrumbs,
    render_vscode_statusbar,
)
from .navigation import (
    clean_html,
    render_vscode_menubar,
    render_vscode_titlebar,
)
from .theme_applicator import apply_custom_theme

__all__ = [
    "apply_custom_theme",
    "clean_html",
    "render_cluster_pulse_bar",
    "render_page_header",
    "render_vscode_breadcrumbs",
    "render_vscode_menubar",
    "render_vscode_statusbar",
    "render_vscode_titlebar",
]
