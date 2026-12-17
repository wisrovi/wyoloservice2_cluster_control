"""Tasks sweeps and quarantine frontend client mixin."""

from typing import Any, Dict
import requests

from .tasks_queues_client import TasksQueuesClientMixin


class TasksSweepsClientMixin(TasksQueuesClientMixin):
    """Client mixin for Optuna sweeps, pod lifecycles, and dead-letter queue operations."""

    def get_task_k8s_events(self, token: str, study_id: str) -> Dict[str, Any]:
        """Retrieves Kubernetes pod events for a study.

        Args:
            token: JWT token string.
            study_id: Study ID.

        Returns:
            Pod events dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/k8s-events"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def kill_task_pod(self, token: str, study_id: str) -> Dict[str, Any]:
        """Terminates a running Kubernetes pod for a study.

        Args:
            token: JWT token string.
            study_id: Study ID.

        Returns:
            Operation result dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/kill-pod"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def list_optuna_sweeps(self, token: str) -> Dict[str, Any]:
        """Lists active and completed Optuna sweeps.

        Args:
            token: JWT token string.

        Returns:
            Dictionary of sweeps.
        """
        url = f"{self.base_url}/api/v1/tasks/sweeps"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def cancel_optuna_sweep(self, token: str, sweep_name: str) -> Dict[str, Any]:
        """Cancels an ongoing Optuna sweep.

        Args:
            token: JWT token string.
            sweep_name: Sweep identifier.

        Returns:
            Cancellation result dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/sweeps/{sweep_name}/cancel"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def list_quarantined_tasks(self, token: str) -> Dict[str, Any]:
        """Lists quarantined DLQ tasks.

        Args:
            token: JWT token string.

        Returns:
            Dictionary of quarantined tasks.
        """
        url = f"{self.base_url}/api/v1/tasks/quarantine"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def retry_quarantined_task(self, token: str, task_id: str) -> Dict[str, Any]:
        """Re-enqueues a quarantined task.

        Args:
            token: JWT token string.
            task_id: Task identifier.

        Returns:
            Operation status dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/quarantine/{task_id}/retry"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def purge_quarantined_task(self, token: str, task_id: str) -> Dict[str, Any]:
        """Permanently purges a task from DLQ quarantine.

        Args:
            token: JWT token string.
            task_id: Task identifier.

        Returns:
            Operation status dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/quarantine/{task_id}"
        resp = requests.delete(url, headers=self._headers(token))
        return resp.json()
