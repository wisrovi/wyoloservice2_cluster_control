"""Workbench View Dispatcher and Router.

Routes active page names to their corresponding view rendering procedures.
"""

from typing import Any
from frontend.views.overview_view import render_overview
from frontend.views.invokers_view import render_invokers
from frontend.views.dispatch_view import render_dispatch
from frontend.views.tasks_view import render_tasks
from frontend.views.storage_view import render_storage
from frontend.views.history_view import render_history
from frontend.views.benchmarks_view import render_benchmarks
from frontend.views.finops_view import render_finops
from frontend.views.capabilities_view import render_capabilities
from frontend.views.audit_view import render_audit
from frontend.views.settings_view import render_settings


def dispatch_workbench_view(active_page: str, api_client: Any, token: str) -> None:
    """Dispatches and executes the renderer for the active workbench view.

    Args:
        active_page: The title/identifier of the active page view.
        api_client: Initialized ClusterApiClient instance.
        token: Current session JWT or authorization token.

    Returns:
        None.
    """
    view_dispatchers = {
        "📊 Operations Center": render_overview,
        "⚙️ Nodes & Invokers": render_invokers,
        "🚀 Dispatch & Scheduler": render_dispatch,
        "📋 Tasks & Queues Monitor": render_tasks,
        "📁 Storage & Volumes": render_storage,
        "📈 Job History": render_history,
        "🏆 GPU Benchmarks": render_benchmarks,
        "🌿 FinOps & Energy (Green AI)": render_finops,
        "🔬 Cluster Capabilities": render_capabilities,
        "📜 Audit & Security": render_audit,
        "🛠️ Maintenance & Settings": render_settings,
    }

    renderer = view_dispatchers.get(active_page)
    if renderer is not None:
        renderer(api_client, token)
