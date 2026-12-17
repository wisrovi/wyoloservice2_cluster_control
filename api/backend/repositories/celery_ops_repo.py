"""Celery task prioritization, redirection, and queue cancellation mixin."""

from typing import Any, Dict, List

class CeleryOpsRepoMixin:
    """Repository mixin for promoting, reassigning, and deleting queued Celery tasks."""

    def reassign_celery_task(self, task_id: str, target_queue: str = "wyolo_gpu_queue", user: str = "admin") -> Dict[str, Any]:
        """Moves a queued Celery task from any queue to a specified target queue.

        Args:
            task_id: Identifier of the queued task.
            target_queue: Destination Celery queue name.
            user: Initiating username.

        Returns:
            Dict[str, Any]: Status of task transfer operation.
        """
        queue_names = self._get_all_candidate_queues()
        found_item = None
        source_queue = None

        for q_name in queue_names:
            items = self.client.lrange(q_name, 0, -1)
            for item in items:
                if task_id.encode("utf-8") in item:
                    found_item = item
                    source_queue = q_name
                    self.client.lrem(q_name, 1, item)
                    break
            if found_item:
                break

        if not found_item or not source_queue:
            return {
                "status": "not_found",
                "message": f"Task {task_id} was not found in any queue.",
            }

        self.client.lpush(target_queue, found_item)
        self.log_admin_action(
            action="reassign_task",
            target=task_id,
            details=f"Reassigned task from {source_queue} to {target_queue}",
            user=user,
        )
        return {
            "status": "success",
            "message": f"Task {task_id} successfully moved from '{source_queue}' to '{target_queue}'.",
            "task_id": task_id,
            "source_queue": source_queue,
            "target_queue": target_queue,
        }

    def promote_celery_task(self, task_id: str, target_queue: str = "gpus_high", user: str = "admin") -> Dict[str, Any]:
        """Moves a queued Celery task to a higher priority queue in Redis.

        Args:
            task_id: Identifier of the queued task.
            target_queue: Priority queue name to target.
            user: Initiating operator username.

        Returns:
            Dict[str, Any]: Status of task promotion.
        """
        queue_names = self._get_all_candidate_queues()
        found_item = None
        source_queue = None

        for q_name in queue_names:
            try:
                items = self.client.lrange(q_name, 0, -1)
                for item in items:
                    if task_id.encode("utf-8") in item:
                        found_item = item
                        source_queue = q_name
                        self.client.lrem(q_name, 1, item)
                        break
                if found_item:
                    break
            except Exception:
                continue

        if not found_item:
            return {
                "status": "error",
                "message": f"Task {task_id} was not found in any queue.",
            }

        self.client.lpush(target_queue, found_item)
        self.log_admin_action(
            action="promote_task",
            target=task_id,
            details=f"Promoted task from {source_queue} to {target_queue}",
            user=user,
        )
        return {
            "status": "success",
            "message": f"Task {task_id} successfully promoted from '{source_queue}' to '{target_queue}'.",
            "task_id": task_id,
            "source_queue": source_queue,
            "target_queue": target_queue,
        }

    def delete_celery_task(self, task_id: str, user: str = "admin") -> Dict[str, Any]:
        """Removes a queued Celery task before it starts running.

        Args:
            task_id: Celery task ID to delete.
            user: Initiating operator username.

        Returns:
            Dict[str, Any]: Deletion result summary.
        """
        queue_names = self._get_all_candidate_queues()
        deleted = False
        source_queue = None

        for q_name in queue_names:
            try:
                items = self.client.lrange(q_name, 0, -1)
                for item in items:
                    if task_id.encode("utf-8") in item:
                        self.client.lrem(q_name, 1, item)
                        deleted = True
                        source_queue = q_name
                        break
                if deleted:
                    break
            except Exception:
                continue

        if not deleted:
            return {
                "status": "error",
                "message": f"Task {task_id} was not found in waiting queues.",
            }

        self.log_admin_action(
            action="delete_queued_task",
            target=task_id,
            details=f"Removed queued task from {source_queue}",
            user=user,
        )
        return {
            "status": "success",
            "message": f"Task {task_id} successfully removed from queue '{source_queue}'.",
            "task_id": task_id,
            "source_queue": source_queue,
        }

    def delete_celery_tasks_batch(self, task_ids: List[str], user: str = "admin") -> Dict[str, Any]:
        """Removes multiple queued Celery tasks before they start running.

        Args:
            task_ids: List of Celery task IDs to remove.
            user: Initiating operator username.

        Returns:
            Dict[str, Any]: Batch deletion counts and remaining list.
        """
        if not task_ids:
            return {"status": "success", "deleted_count": 0, "deleted_tasks": [], "remaining_count": 0}

        queue_names = self._get_all_candidate_queues()
        deleted_tasks: List[str] = []
        target_set = set(task_ids)

        for q_name in queue_names:
            try:
                items = self.client.lrange(q_name, 0, -1)
                for item in items:
                    for tid in list(target_set):
                        if tid.encode("utf-8") in item:
                            self.client.lrem(q_name, 1, item)
                            deleted_tasks.append(tid)
                            target_set.discard(tid)
                            break
                if not target_set:
                    break
            except Exception:
                continue

        if deleted_tasks:
            self.log_admin_action(
                action="batch_delete_queued_tasks",
                target=f"{len(deleted_tasks)} tasks",
                details=f"Removed {len(deleted_tasks)} queued tasks",
                user=user,
            )

        return {
            "status": "success",
            "deleted_count": len(deleted_tasks),
            "deleted_tasks": deleted_tasks,
            "remaining_count": len(target_set),
        }
