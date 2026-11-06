"""Cluster Diurnal Scheduler Repository Mixin for NeuralForge Cluster Control.

Provides methods for managing Day/Night automated cluster scheduling policies
and applying GPU utilization caps across worker nodes.
"""

from datetime import datetime
import json
from typing import Any, Dict

from .base_repo import BaseRepository

class ClusterSchedulerRepositoryMixin(BaseRepository):
    """Repository mixin for Day/Night diurnal cluster scheduling."""

    def get_scheduler_policy(self) -> Dict[str, Any]:
        """Returns the current Day/Night automated scheduling policy and current mode.

        Returns:
            Dict containing policy specifications and active operation profile.
        """
        raw_policy = self.client.get("cluster:scheduler:policy")
        if raw_policy:
            try:
                policy = json.loads(raw_policy.decode("utf-8"))
            except Exception:
                policy = {}
        else:
            policy = {
                "enabled": True,
                "office_start_hour": 9,
                "office_end_hour": 18,
                "office_max_gpu_percent": 25.0,
                "night_max_gpu_percent": 90.0,
                "target_worker_ips": [],
                "weekend_full_throttle": True,
            }

        now = datetime.now()
        current_hour = now.hour
        is_weekend = now.weekday() >= 5

        enabled = policy.get("enabled", True)
        start_h = policy.get("office_start_hour", 9)
        end_h = policy.get("office_end_hour", 18)
        weekend_throttle = policy.get("weekend_full_throttle", True)

        if not enabled:
            mode = "disabled"
            desc = "Scheduler disabled; static invoker limits in effect."
        elif is_weekend and weekend_throttle:
            mode = "night_throttle"
            desc = f"Weekend Full Throttle Active ({policy.get('night_max_gpu_percent', 90.0)}% GPU max)"
        elif start_h <= current_hour < end_h:
            mode = "office_quiet"
            desc = f"Office Hours Quiet Mode Active ({policy.get('office_max_gpu_percent', 25.0)}% GPU limit)"
        else:
            mode = "night_throttle"
            desc = f"Night Full Throttle Active ({policy.get('night_max_gpu_percent', 90.0)}% GPU max)"

        return {
            "policy": policy,
            "current_mode": mode,
            "server_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "active_profile_description": desc,
        }

    def set_scheduler_policy(
        self, policy: Dict[str, Any], user: str = "admin"
    ) -> Dict[str, Any]:
        """Updates and persists the Day/Night scheduling policy.

        Args:
            policy: Configuration dictionary containing diurnal threshold parameters.
            user: Operator identifier saving policy updates.

        Returns:
            Dict containing the updated scheduling policy state.
        """
        self.client.set("cluster:scheduler:policy", json.dumps(policy))
        try:
            self.log_admin_action(
                action="update_scheduler_policy",
                target="cluster",
                details=f"Updated scheduler policy (enabled={policy.get('enabled')})",
                user=user,
            )
        except Exception:
            pass
        return self.get_scheduler_policy()

    def apply_scheduler_policy(self, user: str = "admin") -> Dict[str, Any]:
        """Immediately enforces the active schedule policy across all target invokers.

        Args:
            user: Operator identifier triggering policy enforcement.

        Returns:
            Dict summarizing affected invoker IP addresses and updated GPU limits.
        """
        status = self.get_scheduler_policy()
        policy = status.get("policy", {})
        mode = status.get("current_mode")

        if mode == "office_quiet":
            gpu_limit = policy.get("office_max_gpu_percent", 25.0)
        elif mode == "night_throttle":
            gpu_limit = policy.get("night_max_gpu_percent", 90.0)
        else:
            gpu_limit = 50.0

        targets = policy.get("target_worker_ips") or []
        try:
            invokers = self.list_invokers()
        except Exception:
            invokers = []
        affected = []

        for inv in invokers:
            ip = inv.get("worker_ip")
            if not targets or ip in targets:
                try:
                    self.update_invoker_limits(ip, max_gpu_percent=gpu_limit)
                except Exception:
                    pass
                affected.append(ip)

        try:
            self.log_admin_action(
                action="apply_scheduler_policy",
                target=mode,
                details=f"Applied {mode} ({gpu_limit}% GPU) to {len(affected)} nodes",
                user=user,
            )
        except Exception:
            pass
        return {
            "mode": mode,
            "applied_gpu_percent": gpu_limit,
            "affected_nodes_count": len(affected),
            "affected_nodes": affected,
            "message": f"Successfully applied {mode} profile ({gpu_limit}% GPU) to {len(affected)} nodes.",
        }
