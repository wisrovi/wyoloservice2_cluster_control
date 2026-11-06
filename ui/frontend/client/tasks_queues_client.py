"""Task queues and live diagnostics frontend client mixin."""

from typing import Any, Dict
import requests

from .base_client import BaseApiClient


class TasksQueuesClientMixin(BaseApiClient):
    """Client mixin for Celery queue inspection, priority promotion, and diagnostics."""

    def get_celery_queues(self, token: str) -> Dict[str, Any]:
        """Inspects real-time state of Celery broker queues.

        Args:
            token: JWT token string.

        Returns:
            Dictionary detailing queue depths and messages.
        """
        url = f"{self.base_url}/api/v1/tasks/queues"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def promote_celery_task(self, token: str, task_id: str, target_queue: str) -> Dict[str, Any]:
        """Promotes a queued task to a high-priority queue.

        Args:
            token: JWT token string.
            task_id: Celery task ID.
            target_queue: Destination queue name.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/queues/promote"
        resp = requests.post(
            url,
            json={"task_id": task_id, "target_queue": target_queue},
            headers=self._headers(token),
        )
        return resp.json()

    def delete_celery_task(self, token: str, task_id: str) -> Dict[str, Any]:
        """Removes a task from Celery queues.

        Args:
            token: JWT token string.
            task_id: Task identifier.

        Returns:
            Deletion result dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/queues/{task_id}"
        resp = requests.delete(url, headers=self._headers(token))
        return resp.json()

    def get_task_logs(self, token: str, study_id: str, limit: int = 200) -> Dict[str, Any]:
        """Retrieves live stdout/stderr log output for a study.

        Args:
            token: JWT token string.
            study_id: Study identifier.
            limit: Maximum log lines.

        Returns:
            Log payload dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/logs?limit={limit}"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def get_task_diagnostics(self, token: str, study_id: str) -> Dict[str, Any]:
        """Retrieves root-cause failure analysis for a study.

        Args:
            token: JWT token string.
            study_id: Target study ID.

        Returns:
            Diagnostic summary dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/diagnostics"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def reassign_celery_task(self, token: str, task_id: str, target_queue: str) -> Dict[str, Any]:
        """Reassigns a queued task to another invoker's queue.

        Args:
            token: JWT token string.
            task_id: Celery task ID.
            target_queue: Destination queue name.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/queues/reassign"
        resp = requests.post(
            url,
            json={"task_id": task_id, "target_queue": target_queue},
            headers=self._headers(token),
        )
        return resp.json()
