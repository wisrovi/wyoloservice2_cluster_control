"""Invoker remote operations, process killing, and service management mixin."""

from datetime import datetime
import json
import time
from typing import Any, Dict

from .invokers_diagnostics_repo import InvokersDiagnosticsRepoMixin
from .invokers_gpu_proc_repo import InvokersGpuProcRepoMixin

class InvokersOpsRepoMixin(InvokersGpuProcRepoMixin, InvokersDiagnosticsRepoMixin):
    """Repository mixin for GPU process management and remote node administration."""

    def kill_node_gpu_process(
        self, worker_ip: str, pid: int, user: str = "admin"
    ) -> Dict[str, Any]:
        """Sends administrative kill signal to terminate a resident or zombie GPU process on a node.

        Args:
            worker_ip: Node IP address.
            pid: Process ID to terminate.
            user: Initiating operator username.

        Returns:
            Dict[str, Any]: Execution status dictionary.
        """
        raw_proc = self.client.get(f"invoker:{worker_ip}:gpu_processes")
        if raw_proc:
            try:
                parsed_procs = json.loads(raw_proc.decode("utf-8"))
                if isinstance(parsed_procs, dict) and isinstance(parsed_procs.get("processes"), list):
                    updated_procs = {**parsed_procs, "processes": [p for p in parsed_procs["processes"] if isinstance(p, dict) and p.get("pid") != pid]}
                elif isinstance(parsed_procs, list):
                    updated_procs = [p for p in parsed_procs if isinstance(p, dict) and p.get("pid") != pid]
                else:
                    updated_procs = parsed_procs
                self.client.set(
                    f"invoker:{worker_ip}:gpu_processes",
                    json.dumps(updated_procs),
                    ex=86400,
                )
            except Exception:
                pass

        action_payload = {
            "action": "kill_process",
            "pid": pid,
            "worker_ip": worker_ip,
            "requested_by": user,
            "timestamp": time.time(),
        }
        self.client.publish(
            f"cluster:node:{worker_ip}:actions", json.dumps(action_payload)
        )
        try:
            self.log_admin_action(
                action="kill_gpu_process",
                target=f"{worker_ip}:PID-{pid}",
                details=f"Admin terminated GPU process PID {pid} to reclaim VRAM",
                user=user,
            )
        except Exception:
            pass
        return {
            "status": "success",
            "message": f"Termination signal for process PID {pid} dispatched to {worker_ip}.",
            "pid": pid,
            "worker_ip": worker_ip,
        }

    def restart_node_service(
        self, worker_ip: str, user: str = "admin"
    ) -> Dict[str, Any]:
        """Dispatches an administrative restart signal to the remote invoker agent/service.

        Args:
            worker_ip: IP address of node.
            user: Initiating username.

        Returns:
            Dict[str, Any]: Operation status report.
        """
        invoker = self.get_invoker(worker_ip)
        if not invoker:
            return {"status": "not_found", "message": f"Invoker {worker_ip} not found"}

        self.client.set(
            f"invoker:{worker_ip}:restart_signal",
            json.dumps({
                "timestamp": datetime.now().isoformat(),
                "requested_by": user,
                "action": "restart_service",
            }),
            ex=300,
        )
        try:
            self.log_admin_action(
                action="restart_invoker_service",
                target=worker_ip,
                details=f"Dispatched remote service restart signal for invoker {worker_ip}",
                user=user,
            )
        except Exception:
            pass
        return {
            "status": "success",
            "worker_ip": worker_ip,
            "operation": "restart_service",
            "message": f"Restart signal dispatched to invoker {worker_ip}.",
        }

    def prune_node_docker(
        self, worker_ip: str, user: str = "admin"
    ) -> Dict[str, Any]:
        """Dispatches an administrative Docker prune command to reclaim disk space on an invoker node.

        Args:
            worker_ip: Worker IP address.
            user: Initiating username.

        Returns:
            Dict[str, Any]: Operation dispatch status.
        """
        invoker = self.get_invoker(worker_ip)
        if not invoker:
            return {"status": "not_found", "message": f"Invoker {worker_ip} not found"}

        self.client.set(
            f"invoker:{worker_ip}:prune_signal",
            json.dumps({
                "timestamp": datetime.now().isoformat(),
                "requested_by": user,
                "action": "docker_prune",
            }),
            ex=300,
        )
        try:
            self.log_admin_action(
                action="prune_node_docker",
                target=worker_ip,
                details=f"Dispatched docker prune command to invoker {worker_ip} to free disk space",
                user=user,
            )
        except Exception:
            pass
        return {
            "status": "success",
            "worker_ip": worker_ip,
            "operation": "docker_prune",
            "message": f"Docker prune command dispatched to invoker {worker_ip}.",
        }
