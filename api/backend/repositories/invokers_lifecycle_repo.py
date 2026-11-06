"""Invoker lifecycle, Celery worker name resolution repository mixin."""

from typing import List

from backend.repositories.base_repo import get_celery_app
from .invokers_pause_drain_repo import InvokersPauseDrainRepoMixin

class InvokersLifecycleRepoMixin(InvokersPauseDrainRepoMixin):
    """Repository mixin for invoker lifecycle state and Celery worker identification."""

    def resolve_celery_worker_names(self, worker_ip: str) -> List[str]:
        """Resolves active Celery worker names matching a specific node IP address.

        Args:
        worker_ip: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        target_workers = []
        try:
            app = get_celery_app()
            insp = app.control.inspect(timeout=1.0)
            active_q = insp.active_queues() or {}
            for w_name, q_list in active_q.items():
                if "NAS_Train_service" in w_name:
                    continue
                for q in q_list:
                    if q.get("name") == worker_ip:
                        target_workers.append(w_name)
                        break

            if not target_workers:
                ping_res = insp.ping() or {}
                for w_name in ping_res.keys():
                    if "NAS_Train_service" in w_name:
                        continue
                    if worker_ip.replace(".", "-") in w_name or f"@{worker_ip}" in w_name:
                        target_workers.append(w_name)
        except Exception:
            pass

        return target_workers
