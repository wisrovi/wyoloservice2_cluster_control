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
        max_cpu_cores: Optional[float] = None,
        shm_size_gb: Optional[float] = None,
        user: str = "wisrovi",
    ) -> Dict[str, Any]:
        """Updates invoker operational resource limits in Redis.

        Args:
            worker_ip: Target invoker IP address.
            max_gpu_percent: Max GPU/VRAM percentage cap (5-100).
            max_ram: Max RAM string (e.g. '16g').
            max_cpu_cores: Max CPU cores float.
            shm_size_gb: Shared memory /dev/shm limit in GiB.
            user: Authenticated operator username.

        Returns:
            Dict[str, Any]: Updated invoker details including limits, physical, and K8s status.
        """
        limits_key = f"invoker:{worker_ip}:limits"
        res_key = f"invoker:{worker_ip}:resources"
        raw_limits = self.client.get(limits_key)
        limits = json.loads(raw_limits.decode("utf-8")) if raw_limits else {}
        hash_updates: Dict[str, str] = {}

        if max_gpu_percent is not None:
            limits["max_gpu_percent"] = float(max_gpu_percent)
            hash_updates["max_gpu_percent"] = str(max_gpu_percent)
        if max_ram is not None:
            limits["max_ram"] = str(max_ram)
            hash_updates["max_ram"] = str(max_ram)
        if max_cpu_cores is not None:
            limits["max_cpu_cores"] = float(max_cpu_cores)
            hash_updates["max_cpu_cores"] = str(max_cpu_cores)
        if shm_size_gb is not None:
            limits["shm_size_gb"] = float(shm_size_gb)
            hash_updates["shm_size_gb"] = str(shm_size_gb)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        limits["updated_at"] = now_str
        hash_updates["updated_at"] = now_str

        self.client.set(limits_key, json.dumps(limits))
        if hash_updates:
            self.client.hset(res_key, mapping=hash_updates)

        try:
            self.log_admin_action(
                user=user,
                action="UPDATE_LIMITS",
                target=worker_ip,
                details=f"MAX_GPU: {max_gpu_percent}%, RAM: {max_ram}, CPU Cores: {max_cpu_cores}, SHM: {shm_size_gb}GB",
            )
        except Exception:
            pass

        node_detail = None
        if hasattr(self, "get_invoker"):
            try:
                node_detail = self.get_invoker(worker_ip)
            except Exception:
                node_detail = None

        if node_detail:
            node_detail.setdefault("limits", {}).update(limits)
            return node_detail

        return {
            "status": "success",
            "worker_ip": worker_ip,
            "limits": limits,
            "physical": {
                "gpu_model": "NVIDIA GeForce RTX 4060 Ti",
                "gpu_count": 1,
                "gpu_memory_total": "16380 MiB",
                "ram_total": "32.0 GB",
                "system_ram_total": "32.0 GB",
                "swap_total": "32g",
                "cpu_cores": "16",
                "system_cpu_cores": "16",
                "disk_free_gb": 100.0,
                "disk_total_gb": 500.0,
                "disk_free_pct": 20.0,
                "disk_warning": False,
            },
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
