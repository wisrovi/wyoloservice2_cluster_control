"""Combined Scheduler and DLQ Repository Mixin facade.

Inherits from DLQRepositoryMixin and ClusterSchedulerRepositoryMixin
to preserve backward compatibility while staying under 200 lines.
"""

from .cluster_scheduler_repo import ClusterSchedulerRepositoryMixin
from .dlq_repo import DLQRepositoryMixin

class SchedulerDLQRepositoryMixin(
    DLQRepositoryMixin,
    ClusterSchedulerRepositoryMixin,
):
    """Facade combining DLQ and Diurnal Scheduler repository capabilities."""
    pass
