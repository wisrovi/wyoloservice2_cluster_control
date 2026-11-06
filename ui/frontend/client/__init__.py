"""Modular frontend HTTP client package."""

from .auth_client import AuthClientMixin
from .base_client import BaseApiClient
from .cluster_client import ClusterClientMixin
from .invokers_client import InvokersClientMixin
from .tasks_client import TasksClientMixin


class ClusterApiClient(
    AuthClientMixin,
    InvokersClientMixin,
    TasksClientMixin,
    ClusterClientMixin,
    BaseApiClient,
):
    """Unified HTTP API client for NeuralForge Cluster Control frontend."""
    pass


__all__ = [
    "AuthClientMixin",
    "BaseApiClient",
    "ClusterApiClient",
    "ClusterClientMixin",
    "InvokersClientMixin",
    "TasksClientMixin",
]
