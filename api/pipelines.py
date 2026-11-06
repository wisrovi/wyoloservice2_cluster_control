"""WPipe DAG definition module for Cluster Control API."""

import os
from typing import Optional
from wpipe import Pipeline

from backend import __version__
from states import CheckRedisConnection, LoadApiSettings, SeedAdminUser, ServeApi


def cluster_admin_api_pipeline(serve_step: Optional[ServeApi] = None) -> Pipeline:
    """Build the API startup pipeline.

    DAG: LoadApiSettings -> CheckRedisConnection -> SeedAdminUser -> ServeApi

    Args:
        serve_step: Optional custom serving step (used by tests to avoid blocking).

    Returns:
        Pipeline: Configured WPipe pipeline.
    """
    pipeline = Pipeline(
        pipeline_name="cluster_admin_api",
        pipeline_version=__version__,
        tracking_db=os.getenv("WPIPE_TRACKING_DB") or None,
        show_progress=False,
        verbose=False,
        max_retries=0,
    )
    pipeline.set_steps(
        [
            LoadApiSettings(),
            CheckRedisConnection(),
            SeedAdminUser(),
            serve_step or ServeApi(),
        ]
    )
    return pipeline
