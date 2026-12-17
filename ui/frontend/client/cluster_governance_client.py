"""Cluster datasets, images, and scheduler frontend client mixin."""

from typing import Any, Dict, Optional
import requests

from .base_client import BaseApiClient


class ClusterGovernanceClientMixin(BaseApiClient):
    """Client mixin for cluster image broadcasting, dataset inspection, and scheduler policies."""

    def get_cluster_images_status(
        self,
        token: str,
        target_image: str = "wisrovi/train_service:worker_executor_v1.0.0",
    ) -> Dict[str, Any]:
        """Returns Docker image sync status across workers.

        Args:
            token: JWT token string.
            target_image: Docker image name and tag.

        Returns:
            Image status report dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/images/status"
        resp = requests.get(url, params={"target_image": target_image}, headers=self._headers(token))
        return resp.json()

    def trigger_broadcast_docker_pull(
        self,
        token: str,
        target_image: str = "wisrovi/train_service:worker_executor_v1.0.0",
    ) -> Dict[str, Any]:
        """Triggers broadcast docker pull excluding NAS manager.

        Args:
            token: JWT token string.
            target_image: Docker image to pull.

        Returns:
            Broadcast result dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/images/broadcast-pull"
        resp = requests.post(url, params={"target_image": target_image}, headers=self._headers(token))
        return resp.json()

    def inspect_dataset(self, token: str, dataset_path: str) -> Dict[str, Any]:
        """Pre-flight check for dataset directory on workers.

        Args:
            token: JWT token string.
            dataset_path: Path to dataset folder.

        Returns:
            Inspection result dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/datasets/inspect"
        resp = requests.get(url, params={"dataset_path": dataset_path}, headers=self._headers(token))
        return resp.json()

    def list_available_datasets(self, token: str, base_path: str = "/examples") -> Dict[str, Any]:
        """Lists available datasets on shared mounts.

        Args:
            token: JWT token string.
            base_path: Base directory to search.

        Returns:
            Available datasets dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/datasets/available"
        resp = requests.get(url, params={"base_path": base_path}, headers=self._headers(token))
        return resp.json()

    def get_scheduler_policy(self, token: str) -> Dict[str, Any]:
        """Retrieves Day/Night scheduling policy.

        Args:
            token: JWT token string.

        Returns:
            Scheduler policy dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/scheduler/policy"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def set_scheduler_policy(self, token: str, policy: Dict[str, Any]) -> Dict[str, Any]:
        """Updates Day/Night scheduling policy.

        Args:
            token: JWT token string.
            policy: Configuration dictionary.

        Returns:
            Updated policy dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/scheduler/policy"
        resp = requests.post(url, json=policy, headers=self._headers(token))
        return resp.json()

    def apply_scheduler_policy(self, token: str) -> Dict[str, Any]:
        """Enforces current day/night schedule profile across all target invoker nodes immediately.

        Args:
            token: JWT token string.

        Returns:
            Application result dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/scheduler/apply-policy"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def get_support_bundle(self, token: str) -> Dict[str, Any]:
        """Exports diagnostic support bundle snapshot.

        Args:
            token: JWT token string.

        Returns:
            Support bundle payload dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/support-bundle"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def test_rich_webhook(
        self,
        token: str,
        event_type: str = "study_completed",
        custom_payload: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Tests rich Discord/Slack embed notification delivery.

        Args:
            token: JWT token string.
            event_type: Alert event category.
            custom_payload: Optional custom metadata.

        Returns:
            Delivery status dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/webhook/test-rich"
        payload = {"event_type": event_type, "custom_payload": custom_payload or {}}
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()
