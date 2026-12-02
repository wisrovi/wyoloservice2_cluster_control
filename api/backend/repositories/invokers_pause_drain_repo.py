"""Invoker node pause, resume, and drain lifecycle operations repository mixin."""

from datetime import datetime, timedelta
import json
from typing import Any, Dict, List, Optional

from .base_repo import BaseRepository, get_celery_app

PUBLIC_QUEUES: List[str] = ["gpus_high", "gpus_medium", "gpus_low", "wyolo_gpu_queue"]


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
        """Pauses or resumes an invoker node without overwriting its GPU limit.

        Args:
            worker_ip: Target invoker IP address.
            action: 'pause' or 'resume'.
            mode: 'temporal', 'perpetual', or 'until'.
            hours: Duration in hours when mode is 'temporal'.
            until_time: Optional HH:MM or YYYY-MM-DD HH:MM:SS wakeup time.
            user: Authenticated operator username.

        Returns:
            Dict[str, Any]: Updated pause state summary.
        """
        key_pause = f"invoker:{worker_ip}:pause"
        key_pause_meta = f"invoker:{worker_ip}:pause_meta"
        key_pause_state = f"invoker:{worker_ip}:pause_state"
        key_pause_until = f"invoker:{worker_ip}:pause_until"
        key_drain = f"invoker:{worker_ip}:drain"
        key_cancel_active = f"invoker:{worker_ip}:cancel_active"
        key_resources = f"invoker:{worker_ip}:resources"

        destinations: List[str] = []
        if hasattr(self, "resolve_celery_worker_names"):
            try:
                destinations = self.resolve_celery_worker_names(worker_ip)
            except Exception:
                destinations = []

        if action == "resume":
            self.client.set(key_pause_state, "active")
            self.client.delete(key_pause_until)
            self.client.delete(key_pause)
            self.client.delete(key_pause_meta)
            self.client.delete(key_drain)
            self.client.delete(key_cancel_active)
            self.client.hset(
                key_resources,
                mapping={"pause_state": "active", "pause_until": "", "drain_reason": ""},
            )

            try:
                if destinations:
                    app = get_celery_app()
                    for q in PUBLIC_QUEUES + [worker_ip]:
                        app.control.add_consumer(q, destination=destinations)
            except Exception:
                pass

            try:
                self.log_admin_action(
                    user=user,
                    action="RESUME",
                    target=worker_ip,
                    details=f"Action: {action}, Mode: {mode}, Hours: {hours}, Until: {until_time}",
                )
            except Exception:
                pass
            return {
                "status": "resumed",
                "worker_ip": worker_ip,
                "pause_state": "active",
                "pause_until": "",
                "mode": None,
                "paused_until": None,
            }

        now = datetime.now()
        target_epoch: Optional[float] = None
        ttl_seconds: Optional[int] = None

        if until_time:
            try:
                target_dt = datetime.strptime(until_time, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                target_dt = datetime.strptime(f"{now.strftime('%Y-%m-%d')} {until_time}", "%Y-%m-%d %H:%M")
            if target_dt <= now:
                target_dt += timedelta(days=1)
            target_epoch = target_dt.timestamp()
            paused_until = target_dt.strftime("%Y-%m-%d %H:%M:%S")
            ttl_seconds = max(int((target_dt - now).total_seconds()), 60)
            p_state = "paused_temporal"
        elif mode == "temporal" and hours:
            target_dt = now + timedelta(hours=hours)
            target_epoch = target_dt.timestamp()
            paused_until = target_dt.strftime("%Y-%m-%d %H:%M:%S")
            ttl_seconds = max(int(hours * 3600), 60)
            p_state = "paused_temporal"
        else:
            paused_until = "perpetual"
            p_state = "paused_perpetual"

        meta = {
            "mode": mode,
            "pause_state": p_state,
            "paused_until": paused_until,
            "pause_until_epoch": target_epoch,
            "paused_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "paused_by": user,
        }

        self.client.set(key_pause_state, p_state)
        if target_epoch is not None:
            self.client.set(key_pause_until, str(target_epoch))
        else:
            self.client.delete(key_pause_until)

        self.client.hset(
            key_resources,
            mapping={
                "pause_state": p_state,
                "pause_until": str(target_epoch) if target_epoch is not None else "",
            },
        )

        if ttl_seconds:
            self.client.set(key_pause, "1", ex=ttl_seconds)
            self.client.set(key_pause_meta, json.dumps(meta), ex=ttl_seconds)
        else:
            self.client.set(key_pause, "1")
            self.client.set(key_pause_meta, json.dumps(meta))

        try:
            if destinations:
                app = get_celery_app()
                for q in PUBLIC_QUEUES:
                    app.control.cancel_consumer(q, destination=destinations)
        except Exception:
            pass

        try:
            self.log_admin_action(
                user=user,
                action="SET_PAUSE",
                target=worker_ip,
                details=f"Action: {action}, State: {p_state}, Mode: {mode}, Hours: {hours}, Until: {until_time}",
            )
        except Exception:
            pass
        return {
            "status": "paused",
            "worker_ip": worker_ip,
            "pause_state": p_state,
            "pause_until": str(target_epoch) if target_epoch is not None else "",
            "mode": mode,
            "paused_until": paused_until,
        }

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
            worker_ip: Target invoker IP address.
            reason: Maintenance reason description.
            evict_active: Whether to terminate active workloads on this node.
            evict: Alias for evict_active parameter.
            user: Authenticated operator username.

        Returns:
            Dict[str, Any]: Drain status and list of evicted studies.
        """
        evict_workloads = bool(evict_active or evict)
        drain_payload = {
            "draining": True,
            "evict": evict_workloads,
            "reason": reason,
            "timestamp": datetime.now().isoformat(),
            "by": user,
        }
        self.client.set(
            f"invoker:{worker_ip}:drain",
            json.dumps(drain_payload),
            ex=86400,
        )
        self.client.set(f"invoker:{worker_ip}:pause_state", "draining")
        self.client.hset(
            f"invoker:{worker_ip}:resources",
            mapping={"pause_state": "draining", "drain_reason": reason},
        )

        destinations: List[str] = []
        if hasattr(self, "resolve_celery_worker_names"):
            try:
                destinations = self.resolve_celery_worker_names(worker_ip)
            except Exception:
                destinations = []

        try:
            if destinations:
                app = get_celery_app()
                for q in PUBLIC_QUEUES:
                    app.control.cancel_consumer(q, destination=destinations)
        except Exception:
            pass

        evicted_studies: List[str] = []
        if evict_workloads:
            self.client.set(f"invoker:{worker_ip}:cancel_active", "1", ex=120)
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
                details=f"Reason: {reason}, Evict active: {evict_workloads}",
            )
        except Exception:
            pass
        return {
            "status": "draining",
            "worker_ip": worker_ip,
            "pause_state": "draining",
            "evicted_studies": evicted_studies,
            "message": f"Invoker {worker_ip} placed in maintenance drain state. Zero further tasks will be scheduled.",
        }
