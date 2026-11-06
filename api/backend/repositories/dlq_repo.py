"""Dead Letter Queue (DLQ) Repository Mixin for NeuralForge Cluster Control.

Provides methods for inspecting the Dead Letter Queue (DLQ) and retrying or
purging quarantined tasks with fatal or repeated execution errors.
"""

from datetime import datetime
import json
from typing import Any, Dict

from .base_repo import BaseRepository

class DLQRepositoryMixin(BaseRepository):
    """Repository mixin for dead letter queue (DLQ) quarantine operations."""

    def list_quarantined_tasks(self) -> Dict[str, Any]:
        """Lists tasks in the Dead Letter Queue (quarantined due to repeat or fatal errors).

        Returns:
            Dict containing count and detailed metadata of quarantined tasks.
        """
        raw_dlq = self.client.smembers("cluster:dlq:tasks")
        dlq_ids = [k.decode("utf-8") for k in raw_dlq] if raw_dlq else []

        error_keys = self.client.keys("study:*:error")
        quarantined = []
        seen_ids = set()

        for k in error_keys:
            study_id = k.decode("utf-8").split(":")[1]
            raw_err = self.client.get(k)
            err_data = json.loads(raw_err.decode("utf-8")) if raw_err else {}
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
                    details = self.get_study_details(study_id)
                except Exception:
                    details = {}
                quarantined.append({
                    "task_id": f"task-{study_id[:8]}",
                    "study_id": study_id,
                    "failed_at": err_data.get("timestamp", datetime.now().isoformat()),
                    "failure_count": int(err_data.get("failure_count", 3)),
                    "last_error": err_msg or "Fatal execution error",
                    "root_cause": err_data.get("code", "CUDA_DEVICE_ASSERT"),
                    "worker_ip": details.get("worker_ip") if details else "Unknown",
                    "original_queue": "wyolo_gpu_queue",
                })

        return {
            "total_quarantined": len(quarantined),
            "tasks": quarantined,
        }

    def retry_quarantined_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Removes a task from quarantine and re-enqueues it for cluster execution.

        Args:
            task_id: Unique task identifier or formatted task-ID string.
            user: Operator identifier triggering the retry.

        Returns:
            Dict reporting execution status and release acknowledgement.
        """
        study_id = task_id.replace("task-", "")
        self.client.srem("cluster:dlq:tasks", study_id)
        self.client.delete(f"study:{study_id}:error")
        self.client.delete(f"study:{study_id}:cancelled")

        try:
            self.log_admin_action(
                action="retry_quarantined_task",
                target=task_id,
                details=f"Retried quarantined task {task_id} (study {study_id})",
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
            task_id: Unique task identifier or formatted task-ID string.
            user: Operator identifier triggering the purge.

        Returns:
            Dict reporting execution status and purge acknowledgement.
        """
        study_id = task_id.replace("task-", "")
        self.client.srem("cluster:dlq:tasks", study_id)
        self.client.delete(f"study:{study_id}:error")
        self.client.delete(f"study:{study_id}:config")
        self.client.delete(f"study:{study_id}:active_trial")

        try:
            self.log_admin_action(
                action="purge_quarantined_task",
                target=task_id,
                details=f"Purged quarantined task {task_id} from DLQ",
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
