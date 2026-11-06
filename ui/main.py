"""Entrypoint of the NeuralForge Cluster Admin UI service (WPipe orchestrated).

Pipeline: LoadUiSettings -> WaitForApi -> LaunchWorkbench
"""

from typing import Any, Optional

from frontend import __version__
from pipelines import cluster_admin_ui_pipeline
from states import LaunchWorkbench, WaitForApi

build_pipeline = cluster_admin_ui_pipeline


def main() -> dict[str, Any]:
    """Run the UI startup pipeline.

    Returns:
        dict[str, Any]: Final pipeline context (after workbench exits).
    """
    print(f"=== NeuralForge Cluster Admin VSCode Workbench UI v{__version__} (WPipe) ===")
    return build_pipeline().run({})


if __name__ == "__main__":
    main()
