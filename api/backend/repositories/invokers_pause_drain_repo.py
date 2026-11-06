"""Invoker node pause, resume, and drain lifecycle operations repository mixin."""

from datetime import datetime, timedelta
import json
from typing import Any, Dict, Optional

from .base_repo import BaseRepository

class InvokersPauseDrainRepoMixin(BaseRepository):
    """Repository mixin for pausing, resuming, and draining invoker nodes."""

    def set_invoker_pause(
        self,
        worker_ip: str,
        action: str = "pause",
        mode: str = "temporal",
        hours: Optional[float] = 4.0,
        until_time: Optional[str] = None,
        user: str = "wisrovi",
    ) -> Dict[str, Any]:
        """Pauses or resumes an invoker node by setting pause keys and updating limits.

        Args:
        worker_ip: Operational parameter for repository execution.
        action: Operational parameter for repository execution.
        mode: Operational parameter for repository execution.
        hours: Operational parameter for repository execution.
        until_time: Operational parameter for repository execution.
        user: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        key_pause = f"invoker:{worker_ip}:pause"
        key_pause_meta = f"invoker:{worker_ip}:pause_meta"

        if action == "resume":
            self.client.delete(key_pause)
            self.client.delete(key_pause_meta)
            self.update_invoker_limits(worker_ip, max_gpu_percent=90.0)
            try:
                self.log_admin_action(
                    user=user,
                    action="RESUME",
                    target=worker_ip,
                    details=f"Action: {action}, Mode: {mode}, Hours: {hours}, Until: {until_time}",
                )
            except Exception:
                pass
            return {"status": "resumed", "worker_ip": worker_ip, "mode": None, "paused_until": None}

        paused_until = None
        now = datetime.now()
        ttl_seconds = None

        if mode == "temporal" and hours:
            paused_until = (now + timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
            ttl_seconds = int(hours * 3600)
        elif mode == "until" and until_time:
            try:
                target_dt = datetime.strptime(until_time, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                target_dt = datetime.strptime(f"{now.strftime('%Y-%m-%d')} {until_time}", "%Y-%m-%d %H:%M")
            if target_dt <= now:
                target_dt += timedelta(days=1)
            paused_until = target_dt.strftime("%Y-%m-%d %H:%M:%S")
            ttl_seconds = max(int((target_dt - now).total_seconds()), 60)
        else:
            paused_until = "perpetual"

        meta = {
            "mode": mode,
            "paused_until": paused_until,
            "paused_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "paused_by": user,
        }

        if ttl_seconds:
            self.client.set(key_pause, "1", ex=ttl_seconds)
            self.client.set(key_pause_meta, json.dumps(meta), ex=ttl_seconds)
        else:
            self.client.set(key_pause, "1")
            self.client.set(key_pause_meta, json.dumps(meta))

        self.update_invoker_limits(worker_ip, max_gpu_percent=0.0)
        try:
            self.log_admin_action(
                user=user,
                action="SET_PAUSE",
                target=worker_ip,
                details=f"Action: {action}, Mode: {mode}, Hours: {hours}, Until: {until_time}",
            )
        except Exception:
            pass
        return {"status": "paused", "worker_ip": worker_ip, "mode": mode, "paused_until": paused_until}

    def set_invoker_drain(
        self,
        worker_ip: str,
        reason: str = "Maintenance",
        evict_active: bool = False,
        evict: bool = False,
        user: str = "wisrovi",
    ) -> Dict[str, Any]:
        """Marks an invoker node as draining and optionally cancels its active tasks.

        Args:
        worker_ip: Operational parameter for repository execution.
        reason: Operational parameter for repository execution.
        evict_active: Operational parameter for repository execution.
        evict: Alias for evict_active parameter.
        user: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        evict_workloads = evict_active or evict
        self.client.set(
            f"invoker:{worker_ip}:drain",
            json.dumps({"reason": reason, "timestamp": datetime.now().isoformat(), "by": user}),
            ex=86400,
        )
        self.update_invoker_limits(worker_ip, max_gpu_percent=0.0)

        evicted_studies = []
        if evict_workloads:
            active_tasks = self.list_active_tasks()
            for t in active_tasks:
                if t.get("worker_ip") == worker_ip:
                    s_id = t.get("study_id")
                    if s_id:
                        self.cancel_study(s_id)
                        evicted_studies.append(s_id)

        try:
            self.log_admin_action(
                user=user,
                action="DRAIN_NODE",
                target=worker_ip,
                details=f"Reason: {reason}, Evict active: {evict_active}",
            )
        except Exception:
            pass
        return {
            "status": "draining",
            "worker_ip": worker_ip,
            "evicted_studies": evicted_studies,
            "message": f"Invoker {worker_ip} placed in maintenance drain state. Zero further tasks will be scheduled.",
        }
