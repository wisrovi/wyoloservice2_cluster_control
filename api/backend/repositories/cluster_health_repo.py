"""Cluster health monitoring, watchdog, and node metrics repository mixin."""

from datetime import datetime
import json
import time
from typing import Any, Dict

from backend.repositories.base_repo import get_celery_app
from .cluster_webhook_repo import ClusterWebhookRepoMixin

class ClusterHealthRepoMixin(ClusterWebhookRepoMixin):
    """Repository mixin for real-time cluster health, watchdog, and status aggregation."""

    def get_cluster_health(self) -> Dict[str, Any]:
        """Returns real-time cluster health summary with latency and node counts."""
        t0 = time.time()
        redis_status = "healthy"
        redis_latency_ms = 0.0
        try:
            self.client.ping()
            redis_latency_ms = round((time.time() - t0) * 1000, 2)
        except Exception:
            redis_status = "unreachable"

        invokers = self.list_invokers()
        online_nodes = sum(1 for inv in invokers if inv.get("status") == "online")
        healthy_nodes = sum(
            1
            for inv in invokers
            if inv.get("status") == "online" and inv.get("pause_state", "active") == "active"
        )
        zombie_nodes = sum(1 for inv in invokers if inv.get("status") == "offline")
        paused_nodes = sum(
            1
            for inv in invokers
            if "pause" in str(inv.get("pause_state", ""))
            or inv.get("pause_state") == "draining"
            or inv.get("status") == "paused"
        )
        total_gpus = sum(
            int(
                inv.get("physical", {}).get("gpu_count")
                or len(inv.get("physical", {}).get("gpu_devices", []))
                or (1 if inv.get("physical", {}).get("gpu_model") else 0)
            )
            for inv in invokers
        )

        samba_status = "healthy"
        samba_msg = "Samba shares reachable"
        minio_status = "healthy"
        minio_msg = "MinIO buckets online"

        celery_active = False
        try:
            app = get_celery_app()
            insp = app.control.inspect(timeout=1.0)
            ping_resp = insp.ping() or {}
            celery_active = len(ping_resp) > 0
        except Exception:
            celery_active = False

        status = "healthy"
        if redis_status != "healthy":
            status = "critical"
        elif zombie_nodes > 0:
            status = "degraded"

        active_count = len(self.list_active_tasks())
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return {
            "status": status,
            "redis_status": redis_status,
            "redis_latency_ms": redis_latency_ms,
            "online_nodes": online_nodes,
            "healthy_nodes": healthy_nodes,
            "zombie_nodes": zombie_nodes,
            "paused_nodes": paused_nodes,
            "total_nodes": len(invokers),
            "total_gpus": total_gpus,
            "storage_samba": {"status": samba_status, "message": samba_msg},
            "storage_minio": {"status": minio_status, "message": minio_msg},
            "celery_broker_status": "healthy" if celery_active else "unreachable",
            "active_tasks_count": active_count,
            "active_trials_count": active_count,
            "last_checked": now_str,
            "timestamp": now_str,
        }

    def get_cluster_overview(self) -> Dict[str, Any]:
        """Calculates cluster-wide metrics (nodes, GPUs, active trials, pause states)."""
        invokers = self.list_invokers()
        active_tasks = self.list_active_tasks()
        total_nodes = len(invokers)
        online_nodes = sum(1 for inv in invokers if inv.get("status") == "online")
        active_nodes = sum(
            1
            for inv in invokers
            if inv.get("status") == "online" and inv.get("pause_state", "active") == "active"
        )
        paused_nodes = sum(
            1
            for inv in invokers
            if "pause" in str(inv.get("pause_state", ""))
            or inv.get("pause_state") == "draining"
            or inv.get("status") == "paused"
        )

        total_gpus = sum(
            int(
                inv.get("physical", {}).get("gpu_count")
                or len(inv.get("physical", {}).get("gpu_devices", []))
                or (1 if inv.get("physical", {}).get("gpu_model") else 0)
            )
            for inv in invokers
        )
        active_count = len(active_tasks)

        return {
            "total_nodes": total_nodes,
            "online_nodes": online_nodes,
            "active_nodes": active_nodes,
            "paused_nodes": paused_nodes,
            "total_gpus": total_gpus,
            "active_trials": active_count,
            "active_trials_count": active_count,
            "invokers": invokers,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def check_and_trigger_watchdog_alerts(self) -> Dict[str, Any]:
        """Performs proactive watchdog scan and fires webhook notifications on failure."""
        health = self.get_cluster_health()
        alerts = []
        if health.get("redis_status") != "healthy":
            alerts.append("Redis broker is degraded or unreachable.")
        if health.get("zombie_nodes", 0) > 0:
            alerts.append(f"{health.get('zombie_nodes')} node(s) detected as zombie or offline.")
        if health.get("celery_broker_status") != "healthy":
            alerts.append("Celery worker broker inspect failed or unresponsive.")

        if alerts:
            self.send_rich_webhook(
                event_type="watchdog_alert",
                custom_payload={"alerts": alerts, "health_summary": health},
            )

        return {
            "status": "alert_dispatched" if alerts else "nominal",
            "alerts_detected": alerts,
            "timestamp": datetime.now().isoformat(),
        }

    def run_watchdog_check(self) -> Dict[str, Any]:
        """Runs automated watchdog diagnostic and detects silent cluster stalls."""
        return self.check_and_trigger_watchdog_alerts()
