"""NeuralForge Cluster Administration Redis Client & Repository facade.

Assembles modular repository mixins under a single ClusterRepository facade,
maintaining 100% backward compatibility while complying with WPipe QA architecture.
"""

from typing import Optional
import redis

from .config import settings
from .repositories import (
    BaseRepository,
    CeleryOpsRepositoryMixin,
    CeleryQueuesRepositoryMixin,
    ClusterAnalyticsRepositoryMixin,
    ClusterHealthRepositoryMixin,
    ClusterImagesRepositoryMixin,
    DatasetsRepositoryMixin,
    InvokersLifecycleRepositoryMixin,
    InvokersOpsRepositoryMixin,
    InvokersRepositoryMixin,
    K8sRepositoryMixin,
    SchedulerDLQRepositoryMixin,
    StorageFinopsRepositoryMixin,
    StudiesDispatchRepositoryMixin,
    StudiesRepositoryMixin,
    SystemAuditRepositoryMixin,
    TaskDiagnosticsRepositoryMixin,
)
from .repositories.base_repo import get_redis_client, get_celery_app

class ClusterRepository(
    InvokersRepositoryMixin,
    InvokersLifecycleRepositoryMixin,
    InvokersOpsRepositoryMixin,
    StudiesRepositoryMixin,
    StudiesDispatchRepositoryMixin,
    TaskDiagnosticsRepositoryMixin,
    CeleryQueuesRepositoryMixin,
    CeleryOpsRepositoryMixin,
    ClusterHealthRepositoryMixin,
    ClusterAnalyticsRepositoryMixin,
    StorageFinopsRepositoryMixin,
    SystemAuditRepositoryMixin,
    K8sRepositoryMixin,
    ClusterImagesRepositoryMixin,
    DatasetsRepositoryMixin,
    SchedulerDLQRepositoryMixin,
    BaseRepository,
):
    """Unified Cluster Control repository combining modular domain mixins.

    Provides high-performance Redis communication, Celery queue inspection,
    node diagnostic instrumentation, and training telemetry tracking.
    """

    def __init__(self, client: Optional[redis.Redis] = None) -> None:
        """Initializes the unified repository with Redis connection.

        Args:
            client: Optional pre-configured Redis client. If None, builds a new connection.
        """
        super().__init__(client=client)

# Singleton instance for FastAPI dependency injection
repo = ClusterRepository()

def get_repo() -> ClusterRepository:
    """Dependency injector yielding the unified ClusterRepository singleton.

    Returns:
        Singleton instance of ClusterRepository.
    """
    return repo
