"""Entrypoint of the NeuralForge Cluster Admin API service (WPipe orchestrated).

Pipeline: LoadApiSettings -> CheckRedisConnection -> SeedAdminUser -> ServeApi
"""

from typing import Any, Optional

from pipelines import cluster_admin_api_pipeline
from backend import __version__
from states import ServeApi

build_pipeline = cluster_admin_api_pipeline


def main() -> dict[str, Any]:
    """Run the API startup pipeline.

    Returns:
        dict[str, Any]: Final pipeline context (after the server stops).
    """
    print(f"=== NeuralForge Cluster Admin API v{__version__} (WPipe) ===")
    return build_pipeline().run({})


if __name__ == "__main__":
    main()
