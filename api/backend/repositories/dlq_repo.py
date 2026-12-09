"""Dead Letter Queue (DLQ) Repository Mixin for NeuralForge Cluster Control."""

from datetime import datetime
import json
from typing import Any, Dict, List

from . import base_repo
from .base_repo import BaseRepository
from .studies_metrics_helper import (
    extract_study_id_from_wyolo_key,
    find_wyolo_keys,
    safe_json_loads,
)

FATAL_ERROR_TERMS = ("cuda", "out of memory", "oom", "nan loss", "fatal", "bus_error", "error", "exception")


class DLQRepositoryMixin(BaseRepository):
    """Repository mixin for dead letter queue (DLQ) quarantine operations."""

    def _resolve_dlq_study_ids(self, task_id: str) -> List[str]:
        """Resolves full study IDs matching an exact or `task-<prefix>` DLQ identifier.

        Args:
            task_id: Exact study_id or `task-<prefix>` identifier.

        Returns:
            List[str]: Resolved candidate study IDs.
        """
        candidates = {task_id}
        stripped = task_id[5:] if task_id.startswith("task-") else task_id
        if stripped:
            candidates.add(stripped)

        for raw_id in self.client.smembers("cluster:dlq:tasks") or []:
            s_id = raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
            if s_id in (task_id, stripped) or (stripped and s_id.startswith(stripped)):
                candidates.add(s_id)

        for k in (self.client.keys("study:*:error") or []):
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and (parts[1] in (task_id, stripped) or (stripped and parts[1].startswith(stripped))):
                candidates.add(parts[1])

        for k in (self.client.keys("wyolo:errors:*") or []):
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            s_id = extract_study_id_from_wyolo_key(k_str)
            if s_id and (s_id in (task_id, stripped) or (stripped and s_id.startswith(stripped))):
                candidates.add(s_id)

        return list(candidates)

    def _append_dlq_entry(
        self,
        quarantined: List[Dict[str, Any]],
        seen_ids: set[str],
        study_id: str,
        err_data: Dict[str, Any],
        dlq_ids: List[str],
        force_include: bool = False,
    ) -> None:
        """Appends a normalized quarantined study record if not already seen."""
        if not study_id or study_id in seen_ids:
            return
        err_msg = str(err_data.get("message") or err_data.get("error") or err_data.get("traceback") or "")
        is_fatal = force_include or any(term in err_msg.lower() for term in FATAL_ERROR_TERMS)
        if study_id not in dlq_ids and not is_fatal:
            return
        seen_ids.add(study_id)
        try:
            details = self.get_study_details(study_id) or {}
        except Exception:
            details = {}
        quarantined.append({
            "task_id": study_id,
            "study_id": study_id,
            "study_name": details.get("study_name") or study_id,
            "failed_at": str(err_data.get("timestamp") or datetime.now().isoformat()),
            "failure_count": int(err_data.get("failure_count", 1)),
            "last_error": err_msg or "Fatal execution error",
            "root_cause": str(err_data.get("code") or "WORKER_PIPELINE_FAILURE"),
            "worker_ip": details.get("worker_ip") or "Unknown",
            "original_queue": details.get("destination_node") or "wyolo_gpu_queue",
        })

    def list_quarantined_tasks(self) -> Dict[str, Any]:
        """Lists tasks in the Dead Letter Queue from `study:*:error`, `wyolo:errors:*`, and `cluster:dlq:tasks`.

        Returns:
            Dict[str, Any]: Count and detailed metadata of quarantined tasks.
        """
        raw_dlq = self.client.smembers("cluster:dlq:tasks") or []
        dlq_ids = [(k.decode("utf-8") if isinstance(k, bytes) else str(k)) for k in raw_dlq]
        quarantined: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()

        for k in (self.client.keys("study:*:error") or []):
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            study_id = k_str.split(":")[1]
            err_data = safe_json_loads(self.client.get(k))
            self._append_dlq_entry(quarantined, seen_ids, study_id, err_data, dlq_ids)

        for k in sorted(self.client.keys("wyolo:errors:*") or []):
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            study_id = extract_study_id_from_wyolo_key(k_str)
            if study_id:
                err_data = safe_json_loads(self.read_wyolo_key(k_str, "error"))
                self._append_dlq_entry(quarantined, seen_ids, study_id, err_data, dlq_ids, force_include=True)

        for study_id in dlq_ids:
            self._append_dlq_entry(
                quarantined,
                seen_ids,
                study_id,
                {"message": "Quarantined in DLQ", "code": "DLQ_ISOLATED", "failure_count": 3},
                dlq_ids,
                force_include=True,
            )

        return {"total_quarantined": len(quarantined), "tasks": quarantined}

    def retry_quarantined_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Removes a task from quarantine, clears error flags, and re-dispatches its config via Celery.

        Args:
            task_id: Full study_id or `task-<prefix>` identifier.
            user: Operator identifier triggering the retry.

        Returns:
            Dict[str, Any]: Execution status and re-dispatch acknowledgement.
        """
        resolved_ids = self._resolve_dlq_study_ids(task_id)
        redispatched = False

        for s_id in resolved_ids:
            cfg = safe_json_loads(self.client.get(f"study:{s_id}:config"))
            if not cfg:
                req_keys = find_wyolo_keys(self.client, "wyolo:request", s_id)
                if req_keys:
                    cfg = safe_json_loads(self.read_wyolo_key(req_keys[-1], "config"))

            self.client.srem("cluster:dlq:tasks", s_id)
            self.client.delete(f"study:{s_id}:error", f"study:{s_id}:cancelled", f"study:{s_id}:cancel", f"wyolo:study:{s_id}:cancel")
            for ek in find_wyolo_keys(self.client, "wyolo:errors", s_id):
                self.client.delete(ek)

            if cfg:
                cfg["study_id"] = cfg.get("study_id") or s_id
                cfg["status"] = "queued"
                sweeper_cfg = cfg.get("sweeper") if isinstance(cfg.get("sweeper"), dict) else {}
                target_queue = str(cfg.get("target_queue") or cfg.get("worker_ip") or sweeper_cfg.get("target_worker_queue") or "gpus_medium")
                self.client.set(f"study:{s_id}:config", json.dumps(cfg))
                self.client.sadd("cluster:active_tasks", s_id)
                try:
                    app = base_repo.get_celery_app()
                    app.send_task("tasks.train_on_gpu_simple", args=[cfg], queue=target_queue, task_id=s_id)
                    redispatched = True
                except Exception:
                    pass

        try:
            self.log_admin_action(
                action="retry_quarantined_task",
                target=task_id,
                details=f"Retried quarantined task {task_id} (redispatched={redispatched})",
                user=user,
            )
        except Exception:
            pass
        return {
            "task_id": task_id,
            "action": "retry",
            "status": "success",
            "message": f"Task {task_id} released from quarantine and {'re-dispatched to Celery' if redispatched else 'cleared for execution'}.",
        }

    def purge_quarantined_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Permanently purges a task from the DLQ and Redis.

        Args:
            task_id: Full study_id or `task-<prefix>` identifier.
            user: Operator identifier triggering the purge.

        Returns:
            Dict[str, Any]: Execution status and purge acknowledgement.
        """
        resolved_ids = self._resolve_dlq_study_ids(task_id)
        for s_id in resolved_ids:
            self.client.srem("cluster:dlq:tasks", s_id)
            self.client.srem("cluster:active_tasks", s_id)
            self.client.delete(
                f"study:{s_id}:error",
                f"study:{s_id}:config",
                f"study:{s_id}:active_trial",
                f"study:{s_id}:cancelled",
                f"study:{s_id}:cancel",
                f"wyolo:study:{s_id}:cancel",
            )
            for ek in find_wyolo_keys(self.client, "wyolo:errors", s_id):
                self.client.delete(ek)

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
