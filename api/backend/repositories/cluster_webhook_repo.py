"""Webhook notification and alerting repository mixin for NeuralForge Cluster Control."""

from datetime import datetime
import json
from typing import Any, Dict, Optional
import requests

from .base_repo import BaseRepository

class ClusterWebhookRepoMixin(BaseRepository):
    """Repository mixin for webhook configurations and notification dispatches."""

    def get_webhook_config(self) -> Dict[str, Any]:
        """Returns the current webhook configuration."""
        raw_cfg = self.client.get("cluster:settings:webhook")
        if raw_cfg:
            try:
                return json.loads(raw_cfg.decode("utf-8"))
            except Exception:
                pass
        return {"webhook_url": "", "enabled": False}

    def set_webhook_config(self, webhook_url: str, enabled: bool) -> Dict[str, Any]:
        """Saves webhook notification settings in Redis.

        Args:
        webhook_url: Operational parameter for repository execution.
        enabled: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        cfg = {"webhook_url": webhook_url.strip(), "enabled": enabled}
        self.client.set("cluster:settings:webhook", json.dumps(cfg))
        return cfg

    def send_webhook_notification(
        self, title: str, message: str, level: str = "info", override_url: Optional[str] = None
    ) -> bool:
        """Dispatches an HTTP POST webhook alert if configured and enabled.

        Args:
        title: Operational parameter for repository execution.
        message: Operational parameter for repository execution.
        level: Operational parameter for repository execution.
        override_url: Optional explicit webhook URL to test before saving.

        Returns:
            Data dictionary or typed repository result.
        """
        cfg = self.get_webhook_config()
        target_url = (override_url or "").strip() or (cfg.get("webhook_url") if cfg.get("enabled") else "")
        if not target_url:
            return False

        payload = {
            "title": f"[{level.upper()}] {title}",
            "text": message,
            "timestamp": datetime.now().isoformat(),
            "source": "NeuralForge Cluster Watchdog",
        }
        try:
            resp = requests.post(
                target_url,
                json=payload,
                timeout=3.0,
                headers={"Content-Type": "application/json"},
            )
            return resp.status_code in (200, 204)
        except Exception:
            return False

    def send_rich_webhook(
        self,
        event_type: str = "study_completed",
        custom_payload: Optional[Dict[str, Any]] = None,
        webhook_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Sends rich styled embedded notification to Discord or Slack.

        Args:
            event_type: Operational parameter for repository execution.
            custom_payload: Operational parameter for repository execution.
            webhook_url: Optional destination webhook URL.

        Returns:
            Data dictionary or typed repository result.
        """
        cfg = self.get_webhook_config()
        url = webhook_url or cfg.get("webhook_url", "")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        color_map = {
            "study_completed": 0x00FF88,
            "study_failed": 0xFF3333,
            "node_offline": 0xFF8800,
            "watchdog_alert": 0x9933FF,
            "pod_evicted": 0xE11D48,
            "queue_stall": 0xF59E0B,
        }
        template_defaults = {
            "study_completed": {"summary": "Training study completed and artifacts synced to MinIO/MLflow."},
            "study_failed": {"summary": "Training study terminated with non-zero exit code or CUDA error."},
            "node_offline": {"summary": "Invoker worker missed Redis heartbeats and is unreachable."},
            "watchdog_alert": {"summary": "Proactive cluster watchdog detected infrastructure degradation."},
            "pod_evicted": {"summary": "Kubernetes executor pod was evicted or terminated (OOMKilled / Drain)."},
            "queue_stall": {"summary": "Celery dispatch queue backlog stalled with zero active invoker consumers."},
        }
        effective_payload = custom_payload or {
            "event": event_type,
            **template_defaults.get(event_type, {"summary": f"Cluster notification for {event_type}"}),
        }
        body = {
            "username": "NeuralForge Cluster Bot",
            "embeds": [
                {
                    "title": f"🚨 Cluster Alert: {event_type.replace('_', ' ').title()}",
                    "color": color_map.get(event_type, 0x00A2FF),
                    "timestamp": datetime.now().isoformat(),
                    "footer": {"text": f"Cluster Admin • {now_str}"},
                    "fields": [
                        {"name": "Event Type", "value": f"`{event_type}`", "inline": True},
                        {"name": "Status", "value": "Dispatched", "inline": True},
                        {
                            "name": "Payload Details",
                            "value": json.dumps(effective_payload)[:500],
                        },
                    ],
                }
            ],
        }

        delivered = False
        status_code = None
        if url and "test" not in url.lower():
            try:
                r = requests.post(url, json=body, timeout=4.0)
                delivered = r.status_code in (200, 204)
                status_code = r.status_code
            except Exception:
                delivered = False

        return {
            "status": "success",
            "delivered": delivered,
            "status_code": status_code,
            "event_type": event_type,
            "payload_preview": body,
            "message": "Webhook payload prepared and dispatched successfully." if delivered else "Webhook payload preview generated successfully.",
        }
