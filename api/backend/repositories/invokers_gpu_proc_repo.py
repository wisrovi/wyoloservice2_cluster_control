"""Invoker GPU process query and inspect repository mixin."""

import json
import re
from typing import Any, Dict, List

from .base_repo import BaseRepository


class InvokersGpuProcRepoMixin(BaseRepository):
    """Repository mixin for querying GPU compute processes on invoker nodes."""

    def get_node_gpu_processes(self, worker_ip: str) -> Dict[str, Any]:
        """Returns real active GPU compute processes for a node (`[]` when idle/absent).

        Args:
            worker_ip: IP address of the node.

        Returns:
            Dict[str, Any]: Dictionary detailing live GPU processes, VRAM usage, and zombie flags.
        """
        invoker = self.get_invoker(worker_ip)  # type: ignore[attr-defined]
        hostname = invoker.get("hostname", f"worker-{worker_ip}") if invoker else f"worker-{worker_ip}"
        gpu_model = invoker.get("physical", {}).get("gpu_model", "Unknown") if invoker else "Unknown"
        gpu_mem_str = invoker.get("physical", {}).get("gpu_memory_total", "8192 MiB") if invoker else "8192 MiB"

        total_vram_mb = 8192.0
        try:
            m = re.search(r"(\d+(\.\d+)?)", gpu_mem_str)
            if m:
                val = float(m.group(1))
                total_vram_mb = val if "mib" in gpu_mem_str.lower() else val * 1024.0
        except Exception:
            pass

        raw_proc = self.read_wyolo_key(f"invoker:{worker_ip}:gpu_processes", "processes") or self.client.get(
            f"invoker:{worker_ip}:gpu_processes"
        )
        processes: List[Dict[str, Any]] = []
        if raw_proc:
            try:
                decoded = raw_proc.decode("utf-8") if isinstance(raw_proc, bytes) else str(raw_proc)
                parsed = json.loads(decoded)
                items = parsed.get("processes", []) if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
                for item in items:
                    if isinstance(item, dict) and item.get("pid") is not None:
                        processes.append({
                            "pid": int(item["pid"]),
                            "name": str(item.get("name") or item.get("process_name") or "python"),
                            "vram_used_mb": float(item.get("vram_used_mb") or item.get("used_gpu_memory_mb") or 0.0),
                            "elapsed": item.get("elapsed"),
                            "is_zombie": bool(item.get("is_zombie", False)),
                            "zombie_reason": item.get("zombie_reason"),
                        })
            except Exception:
                processes = []

        used_vram = sum(float(p.get("vram_used_mb", 0.0) or 0.0) for p in processes)
        free_vram = max(total_vram_mb - used_vram, 0.0)
        has_zombies = any(bool(p.get("is_zombie", False)) for p in processes)

        return {
            "worker_ip": worker_ip,
            "hostname": hostname,
            "gpu_model": gpu_model,
            "total_vram_mb": round(total_vram_mb, 1),
            "used_vram_mb": round(used_vram, 1),
            "free_vram_mb": round(free_vram, 1),
            "processes": processes,
            "has_zombies": has_zombies,
        }
