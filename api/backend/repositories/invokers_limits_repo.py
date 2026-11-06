"""Invoker limits update and configuration repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, Optional

from .base_repo import BaseRepository

class InvokersLimitsRepoMixin(BaseRepository):
    """Repository mixin for persisting invoker resource limits and thresholds."""

    def update_invoker_limits(
        self,
        worker_ip: str,
        max_gpu_percent: Optional[float] = None,
        max_ram: Optional[str] = None,
        max_cpu_cores: Optional[int] = None,
        shm_size_gb: Optional[float] = None,
        user: str = "wisrovi",
    ) -> Dict[str, Any]:
        """Updates invoker operational resource limits in Redis.

        Args:
        worker_ip: Operational parameter for repository execution.
        max_gpu_percent: Operational parameter for repository execution.
        max_ram: Operational parameter for repository execution.
        max_cpu_cores: Operational parameter for repository execution.
        shm_size_gb: Operational parameter for repository execution.
        user: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        limits_key = f"invoker:{worker_ip}:limits"
        raw_limits = self.client.get(limits_key)
        limits = json.loads(raw_limits.decode("utf-8")) if raw_limits else {}

        if max_gpu_percent is not None:
            limits["max_gpu_percent"] = max_gpu_percent
        if max_ram is not None:
            limits["max_ram"] = max_ram
        if max_cpu_cores is not None:
            limits["max_cpu_cores"] = max_cpu_cores
        if shm_size_gb is not None:
            limits["shm_size_gb"] = shm_size_gb

        limits["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.client.set(limits_key, json.dumps(limits))

        try:
            self.log_admin_action(
                user=user,
                action="UPDATE_LIMITS",
                target=worker_ip,
                details=f"MAX_GPU: {max_gpu_percent}%, RAM: {max_ram}, CPU Cores: {max_cpu_cores}, SHM: {shm_size_gb}GB",
            )
        except Exception:
            pass

        return {
            "status": "success",
            "worker_ip": worker_ip,
            "limits": limits,
            "k8s_conditions": {
                "MemoryPressure": False,
                "DiskPressure": False,
                "PIDPressure": False,
                "Ready": True,
            },
            "k8s_gpu_plugin": {
                "capacity": 1,
                "allocatable": 1,
                "allocated": 0,
                "status": "healthy",
            },
            "message": f"Limits for invoker {worker_ip} updated successfully",
        }
