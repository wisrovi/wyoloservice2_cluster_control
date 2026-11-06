"""Invoker process, service, and diagnostic client mixin."""

from typing import Any, Dict
import requests

from .base_client import BaseApiClient


class InvokersOpsClientMixin(BaseApiClient):
    """Client mixin for remote invoker diagnostics, process termination, and service ops."""

    def diagnose_invoker(self, token: str, worker_ip: str) -> Dict[str, Any]:
        """Runs deep socket and Celery diagnostic probes on a node.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.

        Returns:
            Diagnostic report dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/diagnose"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def get_node_gpu_processes(self, token: str, worker_ip: str) -> Dict[str, Any]:
        """Fetches active GPU processes for a node.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.

        Returns:
            Dictionary detailing active processes.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/processes"
        resp = requests.get(url, headers=self._headers(token))
        return resp.json()

    def kill_node_gpu_process(self, token: str, worker_ip: str, pid: int) -> Dict[str, Any]:
        """Dispatches kill signal to a zombie or resident GPU process.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.
            pid: Process ID.

        Returns:
            Operation result dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/kill-process/{pid}"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def restart_node_service(self, token: str, worker_ip: str) -> Dict[str, Any]:
        """Dispatches remote service restart signal to invoker.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/restart-service"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()

    def prune_node_docker(self, token: str, worker_ip: str) -> Dict[str, Any]:
        """Dispatches Docker prune command to reclaim disk space.

        Args:
            token: JWT token string.
            worker_ip: Target node IP.

        Returns:
            Response dictionary.
        """
        url = f"{self.base_url}/api/v1/invokers/{worker_ip}/prune-docker"
        resp = requests.post(url, headers=self._headers(token))
        return resp.json()
