"""Task management and execution frontend client mixin."""

from typing import Any, Dict, List, Optional
import requests

from .tasks_sweeps_client import TasksSweepsClientMixin


class TasksClientMixin(TasksSweepsClientMixin):
    """Client mixin for dispatching, querying, and managing training tasks."""

    def list_active_tasks(self, token: str) -> List[Dict[str, Any]]:
        """Lists active running tasks.

        Args:
            token: JWT token string.

        Returns:
            List of active task dictionaries.
        """
        url = f"{self.base_url}/api/v1/tasks/active"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else []

    def list_task_history(
        self,
        token: str,
        limit: int = 50,
        search: Optional[str] = None,
        author: Optional[str] = None,
        worker_ip: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves historical studies with filtering options.

        Args:
            token: JWT token string.
            limit: Max studies to return.
            search: Keyword search string.
            author: Author filter.
            worker_ip: Node IP filter.
            status: Study state filter.

        Returns:
            List of study records.
        """
        url = f"{self.base_url}/api/v1/tasks/history"
        params = {"limit": limit}
        if search:
            params["search"] = search
        if author:
            params["author"] = author
        if worker_ip:
            params["worker_ip"] = worker_ip
        if status:
            params["status"] = status
        resp = requests.get(url, params=params, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else []

    def quick_launch_task(
        self,
        token: str,
        worker_ip: str,
        model: str,
        dataset: str,
        epochs: int = 1,
        priority: str = "NORMAL",
    ) -> Dict[str, Any]:
        """Dispatches a training task to the Celery queue.

        Args:
            token: JWT token string.
            worker_ip: Assigned node IP.
            model: Model weight name.
            dataset: Filesystem path to dataset.
            epochs: Total epochs.
            priority: 'NORMAL' or 'URGENT'.

        Returns:
            Dispatch response dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/quick-launch"
        payload = {
            "worker_ip": worker_ip,
            "model": model,
            "dataset": dataset,
            "epochs": epochs,
            "priority": priority,
        }
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()

    def get_study_metrics(self, token: str, study_id: str) -> List[Dict[str, Any]]:
        """Retrieves Optuna trial metrics history for plotting.

        Args:
            token: JWT token string.
            study_id: Unique study ID.

        Returns:
            List of trial metric dictionaries.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/metrics"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else []

    def cancel_task(self, token: str, study_id: str) -> Dict[str, Any]:
        """Cancels a running training task.

        Args:
            token: JWT token string.
            study_id: Unique study ID.

        Returns:
            Cancellation result dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/cancel"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def compare_studies(self, token: str, study_ids: List[str]) -> Dict[str, Any]:
        """Compares hyperparameters and metrics across studies.

        Args:
            token: JWT token string.
            study_ids: List of study identifiers.

        Returns:
            Comparison response dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/compare"
        resp = requests.post(url, json={"study_ids": study_ids}, headers=self._headers(token))
        return resp.json()

    def get_study_reproducibility(self, token: str, study_id: str) -> Dict[str, Any]:
        """Retrieves reproducible training artifact manifest.

        Args:
            token: JWT token string.
            study_id: Target study ID.

        Returns:
            Reproducibility dictionary.
        """
        url = f"{self.base_url}/api/v1/tasks/{study_id}/reproducibility"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()
