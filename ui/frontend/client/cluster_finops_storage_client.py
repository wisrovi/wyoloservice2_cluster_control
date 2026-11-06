"""Cluster FinOps, Storage, Green AI, and Smoke test client mixin."""

from typing import Any, Dict
import requests

from .base_client import BaseApiClient


class ClusterFinopsStorageClientMixin(BaseApiClient):
    """Client mixin for storage audit, finops calculations, and green AI metrics."""

    def get_green_ai_metrics(self, token: str) -> Dict[str, Any]:
        """Calculates carbon footprint and green AI metrics.

        Args:
            token: JWT token string.

        Returns:
            Metrics dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/green-ai"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def trigger_watchdog_alert(self, token: str) -> Dict[str, Any]:
        """Performs proactive watchdog check and alerts webhooks.

        Args:
            token: JWT token string.

        Returns:
            Watchdog scan report dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/watchdog/check-and-alert"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def get_storage_admin(self, token: str) -> Dict[str, Any]:
        """Audits Samba CIFS and MinIO S3 storage metrics.

        Args:
            token: JWT token string.

        Returns:
            Storage inspection dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/storage/inspect"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def get_finops_report(self, token: str) -> Dict[str, Any]:
        """Calculates electrical consumption costs across GPUs.

        Args:
            token: JWT token string.

        Returns:
            FinOps cost report dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/finops"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def update_electricity_rate(self, token: str, rate: float) -> Dict[str, Any]:
        """Updates baseline utility electricity rate.

        Args:
            token: JWT token string.
            rate: Electricity rate in EUR per kWh.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/finops/rate"
        resp = requests.post(url, json={"rate_eur_per_kwh": rate}, headers=self._headers(token))
        return resp.json()

    def get_audit_logs(self, token: str, limit: int = 50) -> Dict[str, Any]:
        """Retrieves administrative audit trail.

        Args:
            token: JWT token string.
            limit: Maximum log entries.

        Returns:
            Audit log response dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/audit/logs?limit={limit}"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def get_cluster_capabilities(self, token: str) -> Dict[str, Any]:
        """Queries supported cluster capabilities and R&D modules.

        Args:
            token: JWT token string.

        Returns:
            Catalog response dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/capabilities"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def run_cluster_smoke_test(self, token: str) -> Dict[str, Any]:
        """Executes a 1-click comprehensive cluster health validation.

        Args:
            token: JWT token string.

        Returns:
            Smoke test report dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/smoke-test"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def purge_stale_k8s_pods(self, token: str) -> Dict[str, Any]:
        """Purges terminated Kubernetes pods.

        Args:
            token: JWT token string.

        Returns:
            Operation result dictionary.
        """
        url = f"{self.base_url}/api/v1/cluster/k8s/purge-stale-pods"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()
