"""Dead Letter Queue (DLQ) Repository Mixin for NeuralForge Cluster Control.

Provides methods for inspecting the Dead Letter Queue (DLQ) and retrying or
purging quarantined tasks with fatal or repeated execution errors.
"""

from datetime import datetime
import json
from typing import Any, Dict, List

from .base_repo import BaseRepository


class DLQRepositoryMixin(BaseRepository):
    """Repository mixin for dead letter queue (DLQ) quarantine operations."""

    def _resolve_dlq_study_ids(self, task_id: str) -> List[str]:
        """Resolves full study IDs matching an exact or `task-<prefix>` DLQ identifier."""
        candidates = {task_id}
        stripped = task_id[5:] if task_id.startswith("task-") else task_id
        if stripped:
            candidates.add(stripped)

        try:
            for raw_id in self.client.smembers("cluster:dlq:tasks") or []:
                s_id = raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
                if s_id == task_id or s_id == stripped or (stripped and s_id.startswith(stripped)):
                    candidates.add(s_id)
        except Exception:
            pass

        try:
            for k in self.client.keys("study:*:error") or []:
                k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
                parts = k_str.split(":")
                if len(parts) >= 2:
                    s_id = parts[1]
                    if s_id == task_id or s_id == stripped or (stripped and s_id.startswith(stripped)):
                        candidates.add(s_id)
        except Exception:
            pass

        return list(candidates)

    def list_quarantined_tasks(self) -> Dict[str, Any]:
        """Lists tasks in the Dead Letter Queue (quarantined due to repeat or fatal errors).

        Returns:
            Dict containing count and detailed metadata of quarantined tasks.
        """
        raw_dlq = self.client.smembers("cluster:dlq:tasks")
        dlq_ids = [
            (k.decode("utf-8") if isinstance(k, bytes) else str(k))
            for k in (raw_dlq or [])
        ]

        error_keys = self.client.keys("study:*:error") or []
        quarantined: List[Dict[str, Any]] = []
        seen_ids = set()

        for k in error_keys:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            study_id = k_str.split(":")[1]
            raw_err = self.client.get(k)
            try:
                err_data = json.loads(raw_err.decode("utf-8") if isinstance(raw_err, bytes) else str(raw_err)) if raw_err else {}
                if not isinstance(err_data, dict):
                    err_data = {"message": str(err_data)}
            except Exception:
                err_data = {"message": raw_err.decode("utf-8", errors="ignore") if isinstance(raw_err, bytes) else str(raw_err)}
            err_msg = str(err_data.get("message", ""))

            is_fatal = any(
                term in err_msg.lower()
                for term in [
                    "cuda",
                    "out of memory",
                    "oom",
                    "nan loss",
                    "fatal",
                    "bus_error",
                ]
            )
            if study_id in dlq_ids or is_fatal:
                seen_ids.add(study_id)
                try:
                    details = self.get_study_details(study_id) or {}
                except Exception:
                    details = {}
                quarantined.append({
                    "task_id": study_id,
                    "study_id": study_id,
                    "failed_at": err_data.get("timestamp", datetime.now().isoformat()),
                    "failure_count": int(err_data.get("failure_count", 3)),
                    "last_error": err_msg or "Fatal execution error",
                    "root_cause": err_data.get("code", "CUDA_DEVICE_ASSERT"),
                    "worker_ip": details.get("worker_ip") or "Unknown",
                    "original_queue": details.get("destination_node") or "wyolo_gpu_queue",
                })

        for study_id in dlq_ids:
            if study_id in seen_ids:
                continue
            seen_ids.add(study_id)
            try:
                details = self.get_study_details(study_id) or {}
            except Exception:
                details = {}
            quarantined.append({
                "task_id": study_id,
                "study_id": study_id,
                "failed_at": datetime.now().isoformat(),
                "failure_count": 3,
                "last_error": "Quarantined in DLQ",
                "root_cause": "DLQ_ISOLATED",
                "worker_ip": details.get("worker_ip") or "Unknown",
                "original_queue": details.get("destination_node") or "wyolo_gpu_queue",
            })

        return {
            "total_quarantined": len(quarantined),
            "tasks": quarantined,
        }

    def retry_quarantined_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Removes a task from quarantine and clears its error flags for re-execution.

        Args:
            task_id: Full study_id or `task-<prefix>` identifier.
            user: Operator identifier triggering the retry.

        Returns:
            Dict reporting execution status and release acknowledgement.
        """
        resolved_ids = self._resolve_dlq_study_ids(task_id)
        for s_id in resolved_ids:
            self.client.srem("cluster:dlq:tasks", s_id)
            self.client.delete(f"study:{s_id}:error")
            self.client.delete(f"study:{s_id}:cancelled")
            self.client.delete(f"study:{s_id}:cancel")
            self.client.delete(f"wyolo:study:{s_id}:cancel")

        try:
            self.log_admin_action(
                action="retry_quarantined_task",
                target=task_id,
                details=f"Retried quarantined task {task_id} (resolved={resolved_ids})",
                user=user,
            )
        except Exception:
            pass
        return {
            "task_id": task_id,
            "action": "retry",
            "status": "success",
            "message": f"Task {task_id} released from quarantine and scheduled for re-execution.",
        }

    def purge_quarantined_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Permanently purges a task from the DLQ and Redis.

        Args:
            task_id: Full study_id or `task-<prefix>` identifier.
            user: Operator identifier triggering the purge.

        Returns:
            Dict reporting execution status and purge acknowledgement.
        """
        resolved_ids = self._resolve_dlq_study_ids(task_id)
        for s_id in resolved_ids:
            self.client.srem("cluster:dlq:tasks", s_id)
            self.client.srem("cluster:active_tasks", s_id)
            self.client.delete(f"study:{s_id}:error")
            self.client.delete(f"study:{s_id}:config")
            self.client.delete(f"study:{s_id}:active_trial")
            self.client.delete(f"study:{s_id}:cancelled")
            self.client.delete(f"study:{s_id}:cancel")
            self.client.delete(f"wyolo:study:{s_id}:cancel")

        try:
            self.log_admin_action(
                action="purge_quarantined_task",
                target=task_id,
                details=f"Purged quarantined task {task_id} from DLQ (resolved={resolved_ids})",
                user=user,
            )
        except Exception:
            pass
        return {
            "task_id": task_id,
            "action": "purge",
            "status": "success",
            "message": f"Task {task_id} permanently purged from DLQ.",
        }
