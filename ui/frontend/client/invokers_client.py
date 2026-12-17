"""Invokers and node limits frontend client mixin."""

from typing import Any, Dict, List, Optional
import requests

from .base_client import BaseApiClient
from .invokers_ops_client import InvokersOpsClientMixin


class InvokersClientMixin(InvokersOpsClientMixin, BaseApiClient):
    """Client mixin for managing invoker worker nodes and capacity limits."""

    def list_invokers(self, token: str) -> List[Dict[str, Any]]:
        """Lists all registered cluster invoker workers.

        Args:
            token: JWT token string.

        Returns:
            List of invoker data dictionaries.
        """
        url = f"{self.base_url}/api/v1/invokers"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json() if resp.status_code == 200 else []

    def update_limits(
        self,
        token: str,
        worker_ip: str,
        max_gpu_percent: Optional[float] = None,
        max_ram: Optional[str] = None,
        max_cpu_cores: Optional[int] = None,
        shm_size_gb: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Updates resource limits for an invoker node.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.
            max_gpu_percent: GPU utilization ceiling.
            max_ram: Max system RAM.
            max_cpu_cores: Max CPU cores.
            shm_size_gb: Shared memory allocation in GB.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/limits"
        payload = {}
        if max_gpu_percent is not None:
            payload["max_gpu_percent"] = max_gpu_percent
        if max_ram:
            payload["max_ram"] = max_ram
        if max_cpu_cores is not None:
            payload["max_cpu_cores"] = max_cpu_cores
        if shm_size_gb is not None:
            payload["shm_size_gb"] = shm_size_gb
        resp = requests.put(url, json=payload, headers=self._headers(token))
        return resp.json()

    def set_pause(
        self,
        token: str,
        worker_ip: str,
        action: str = "pause",
        mode: str = "temporal",
        hours: Optional[float] = 4.0,
        until_time: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Pauses or resumes an invoker node.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.
            action: 'pause' or 'resume'.
            mode: 'temporal', 'until', or 'perpetual'.
            hours: Duration in hours.
            until_time: Wall-clock expiration string.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/pause"
        payload = {"action": action, "mode": mode, "hours": hours, "until_time": until_time}
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()

    def batch_update_limits(
        self,
        token: str,
        max_gpu_percent: Optional[float] = None,
        max_ram: Optional[str] = None,
        max_cpu_cores: Optional[int] = None,
        worker_ips: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Batch updates resource limits across multiple nodes.

        Args:
            token: JWT token string.
            max_gpu_percent: GPU percent cap.
            max_ram: Max RAM string.
            max_cpu_cores: CPU cores limit.
            worker_ips: List of target IPs.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/batch/limits"
        payload = {}
        if max_gpu_percent is not None:
            payload["max_gpu_percent"] = max_gpu_percent
        if max_ram:
            payload["max_ram"] = max_ram
        if max_cpu_cores is not None:
            payload["max_cpu_cores"] = max_cpu_cores
        if worker_ips:
            payload["worker_ips"] = worker_ips
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()

    def drain_invoker(
        self, token: str, worker_ip: str, reason: str = "Maintenance", evict: bool = False
    ) -> Dict[str, Any]:
        """Initiates node draining for scheduled maintenance.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.
            reason: Maintenance reason.
            evict: Whether to cancel running tasks.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/drain"
        payload = {"reason": reason, "evict_active": evict}
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()
