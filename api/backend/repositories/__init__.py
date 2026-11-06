"""Repository Mixins Package for NeuralForge Cluster Control API.

Exports all modular repository mixins conforming to the WPipe modular architecture.
"""

from .base_repo import BaseRepository, BaseRedisRepository
from .celery_ops_repo import CeleryOpsRepoMixin
from .celery_queues_repo import CeleryQueuesRepoMixin
from .cluster_analytics_repo import ClusterAnalyticsRepoMixin
from .cluster_health_repo import ClusterHealthRepoMixin
from .cluster_images_repo import ClusterImagesRepositoryMixin
from .datasets_repo import DatasetsRepositoryMixin
from .invokers_lifecycle_repo import InvokersLifecycleRepoMixin
from .invokers_ops_repo import InvokersOpsRepoMixin
from .invokers_repo import InvokersRepoMixin
from .k8s_repo import K8sRepoMixin
from .scheduler_dlq_repo import SchedulerDLQRepositoryMixin
from .storage_finops_repo import StorageFinopsRepoMixin
from .studies_dispatch_repo import StudiesDispatchRepoMixin
from .studies_repo import StudiesRepoMixin
from .system_audit_repo import SystemAuditRepositoryMixin
from .task_diagnostics_repo import TaskDiagnosticsRepoMixin

# Backward-compatible aliases
CeleryOpsRepositoryMixin = CeleryOpsRepoMixin
CeleryQueuesRepositoryMixin = CeleryQueuesRepoMixin
ClusterAnalyticsRepositoryMixin = ClusterAnalyticsRepoMixin
ClusterHealthRepositoryMixin = ClusterHealthRepoMixin
InvokersLifecycleRepositoryMixin = InvokersLifecycleRepoMixin
InvokersOpsRepositoryMixin = InvokersOpsRepoMixin
InvokersRepositoryMixin = InvokersRepoMixin
K8sRepositoryMixin = K8sRepoMixin
StorageFinopsRepositoryMixin = StorageFinopsRepoMixin
StudiesDispatchRepositoryMixin = StudiesDispatchRepoMixin
StudiesRepositoryMixin = StudiesRepoMixin
TaskDiagnosticsRepositoryMixin = TaskDiagnosticsRepoMixin

__all__ = [
    "BaseRepository",
    "BaseRedisRepository",
    "CeleryOpsRepoMixin",
    "CeleryOpsRepositoryMixin",
    "CeleryQueuesRepoMixin",
    "CeleryQueuesRepositoryMixin",
    "ClusterAnalyticsRepoMixin",
    "ClusterAnalyticsRepositoryMixin",
    "ClusterHealthRepoMixin",
    "ClusterHealthRepositoryMixin",
    "ClusterImagesRepositoryMixin",
    "DatasetsRepositoryMixin",
    "InvokersLifecycleRepoMixin",
    "InvokersLifecycleRepositoryMixin",
    "InvokersOpsRepoMixin",
    "InvokersOpsRepositoryMixin",
    "InvokersRepoMixin",
    "InvokersRepositoryMixin",
    "K8sRepoMixin",
    "K8sRepositoryMixin",
    "SchedulerDLQRepositoryMixin",
    "StorageFinopsRepoMixin",
    "StorageFinopsRepositoryMixin",
    "StudiesDispatchRepoMixin",
    "StudiesDispatchRepositoryMixin",
    "StudiesRepoMixin",
    "StudiesRepositoryMixin",
    "SystemAuditRepositoryMixin",
    "TaskDiagnosticsRepoMixin",
    "TaskDiagnosticsRepositoryMixin",
]
