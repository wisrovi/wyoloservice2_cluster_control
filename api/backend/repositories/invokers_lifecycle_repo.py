"""Invoker lifecycle, Celery worker name resolution repository mixin."""

import json
from typing import List

from backend.repositories.base_repo import get_celery_app
from .invokers_pause_drain_repo import InvokersPauseDrainRepoMixin


class InvokersLifecycleRepoMixin(InvokersPauseDrainRepoMixin):
    """Repository mixin for invoker lifecycle state and Celery worker identification."""

    @staticmethod
    def _is_manager_worker(w_name: str) -> bool:
        """Checks whether a Celery worker name belongs to an orchestrator manager."""
        low = w_name.lower()
        return "nas_train_service" in low or "neuralforge-manager" in low

    def resolve_celery_worker_names(self, worker_ip: str) -> List[str]:
        """Resolves active Celery worker names matching a specific node IP address.

        Checks Redis `invoker:{worker_ip}:celery_node_name` first, then
        `invoker:{worker_ip}:heartbeat` JSON `hostname`, and finally Celery `active_queues()`.

        Args:
            worker_ip: Target invoker node IP address.

        Returns:
            List[str]: Resolved Celery worker node names excluding manager nodes.
        """
        target_workers: List[str] = []

        # 1. Check explicit celery_node_name registered in Redis
        try:
            raw_node = self.client.get(f"invoker:{worker_ip}:celery_node_name")
            if raw_node:
                node_str = (raw_node.decode("utf-8") if isinstance(raw_node, bytes) else str(raw_node)).strip()
                if node_str and not self._is_manager_worker(node_str):
                    normalized = node_str if "@" in node_str else f"celery@{node_str}"
                    target_workers.append(normalized)
        except Exception:
            pass

        # 2. Check heartbeat JSON hostname
        if not target_workers:
            try:
                raw_hb = self.client.get(f"invoker:{worker_ip}:heartbeat")
                if raw_hb:
                    hb_str = raw_hb.decode("utf-8") if isinstance(raw_hb, bytes) else str(raw_hb)
                    if hb_str.startswith("{"):
                        hb_data = json.loads(hb_str)
                        cand = (hb_data.get("celery_node_name") or hb_data.get("hostname") or "").strip()
                        if cand and not self._is_manager_worker(cand):
                            normalized = cand if "@" in cand else f"celery@{cand}"
                            if normalized not in target_workers:
                                target_workers.append(normalized)
            except Exception:
                pass

        # 3. Fallback / supplement via Celery inspect active_queues()
        if not target_workers:
            try:
                app = get_celery_app()
                insp = app.control.inspect(timeout=1.0)
                active_q = insp.active_queues() or {}
                for w_name, q_list in active_q.items():
                    if self._is_manager_worker(w_name):
                        continue
                    for q in q_list:
                        if q.get("name") == worker_ip and w_name not in target_workers:
                            target_workers.append(w_name)
                            break

                if not target_workers:
                    ping_res = insp.ping() or {}
                    for w_name in ping_res.keys():
                        if self._is_manager_worker(w_name):
                            continue
                        if (worker_ip.replace(".", "-") in w_name or f"@{worker_ip}" in w_name) and w_name not in target_workers:
                            target_workers.append(w_name)
            except Exception:
                pass

        return target_workers
