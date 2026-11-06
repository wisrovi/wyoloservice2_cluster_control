"""Cluster overview, health, and workload analytics client mixin."""

from typing import Any, Dict
import requests

from .cluster_finops_storage_client import ClusterFinopsStorageClientMixin
from .cluster_governance_client import ClusterGovernanceClientMixin


class ClusterClientMixin(
    ClusterFinopsStorageClientMixin,
    ClusterGovernanceClientMixin,
):
    """Client mixin for cluster-level operations, health, finops, and datasets."""

    def get_overview(self, token: str) -> Dict[str, Any]:
        """Fetches high-level cluster statistics.

        Args:
            token: JWT token string.

        Returns:
            Dictionary containing overview metrics.
        """
        url = f"{self.base_url}/api/v1/cluster/overview"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else {}

    def get_cluster_health(self, token: str) -> Dict[str, Any]:
        """Queries cluster watchdog health status.

        Args:
            token: JWT token string.

        Returns:
            Health status dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/health"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else {}

    def get_webhook_config(self, token: str) -> Dict[str, Any]:
        """Gets webhook notification configuration.

        Args:
            token: JWT token string.

        Returns:
            Configuration dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/webhook"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def save_webhook_config(self, token: str, webhook_url: str, enabled: bool) -> Dict[str, Any]:
        """Saves webhook settings.

        Args:
            token: JWT token string.
            webhook_url: Target webhook URL.
            enabled: Whether webhook is active.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/webhook"
        payload = {"webhook_url": webhook_url, "enabled": enabled}
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()

    def test_webhook(self, token: str) -> Dict[str, Any]:
        """Triggers a test webhook notification.

        Args:
            token: JWT token string.

        Returns:
            Test result dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/webhook/test"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def estimate_duration(
        self, token: str, model: str, epochs: int, dataset: str = "/examples/"
    ) -> Dict[str, Any]:
        """Calculates estimated duration for a training workload.

        Args:
            token: JWT token string.
            model: Model name.
            epochs: Total epochs.
            dataset: Dataset path.

        Returns:
            ETA duration estimation dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/estimate-duration"
        params = {"model": model, "epochs": epochs, "dataset": dataset}
        resp = requests.get(url, params=params, headers=self._headers(token))
        return resp.json()

    def recommend_node(self, token: str, model: str = "yolov8n-cls.pt") -> Dict[str, Any]:
        """Recommends the best available node for a model.

        Args:
            token: JWT token string.
            model: Model name.

        Returns:
            Recommendation dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/recommend-node"
        params = {"model": model}
        resp = requests.get(url, params=params, headers=self._headers(token))
        return resp.json()

    def get_gpu_benchmarks(self, token: str) -> Dict[str, Any]:
        """Retrieves GPU benchmark leaderboard.

        Args:
            token: JWT token string.

        Returns:
            Benchmark leaderboard dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/gpu-benchmarks"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def get_housekeeping_preview(self, token: str) -> Dict[str, Any]:
        """Previews reclaimable storage from stale studies.

        Args:
            token: JWT token string.

        Returns:
            Preview metrics dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/housekeeping/preview"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def purge_housekeeping(self, token: str) -> Dict[str, Any]:
        """Purges stale failed studies from storage.

        Args:
            token: JWT token string.

        Returns:
            Purge outcome dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/housekeeping/purge"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def get_workload_trends(self, token: str) -> Dict[str, Any]:
        """Fetches hourly workload submission trends.

        Args:
            token: JWT token string.

        Returns:
            Trends data dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/trends"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()
