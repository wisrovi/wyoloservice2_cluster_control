"""Cluster Housekeeping and Workload Analytics repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional

from .base_repo import BaseRepository
from .studies_metrics_helper import find_wyolo_keys

class ClusterHousekeepingRepoMixin(BaseRepository):
    """Repository mixin for cluster housekeeping, study purges, and trends."""

    def get_housekeeping_preview(self) -> Dict[str, Any]:
        """Returns reclaimable storage analysis for dead and stale failed studies."""
        stale_failed = []
        try:
            error_keys = self.client.keys("study:*:error")
            for k in error_keys:
                study_id = k.decode("utf-8").split(":")[1]
                stale_failed.append(study_id)
        except Exception:
            pass

        info_mem = {}
        try:
            info_mem = self.client.info(section="memory")
        except Exception:
            pass

        reclaimable_bytes = len(stale_failed) * 2048
        return {
            "stale_failed_studies_count": len(stale_failed),
            "stale_study_ids": stale_failed[:20],
            "redis_memory_human": info_mem.get("used_memory_human", "N/A"),
            "redis_peak_memory_human": info_mem.get("used_memory_peak_human", "N/A"),
            "estimated_reclaimable_bytes": reclaimable_bytes,
            "estimated_reclaimed_kb": reclaimable_bytes // 1024,
        }

    def purge_housekeeping_studies(
        self, target_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Purges orphaned state records and stale failed studies from Redis.

        Deletes `study:{s_id}:config` alongside error/trial/cancel keys so purged
        failed studies never reappear as ghost completed studies.

        Args:
            target_ids: Optional explicit study IDs to purge; defaults to stale failed studies.

        Returns:
            Dict[str, Any]: Purge summary matching `HousekeepingPurgeResponse`.
        """
        purged = 0
        resolved_targets: List[str] = list(target_ids or [])
        try:
            if not resolved_targets:
                error_keys = self.client.keys("study:*:error") or []
                resolved_targets = [
                    (k.decode("utf-8") if isinstance(k, bytes) else str(k)).split(":")[1]
                    for k in error_keys
                ]

            for s_id in resolved_targets:
                keys_to_del = [
                    f"study:{s_id}:config",
                    f"study:{s_id}:error",
                    f"study:{s_id}:cancelled",
                    f"study:{s_id}:cancel",
                    f"wyolo:study:{s_id}:cancel",
                    f"study:{s_id}:active_trial",
                    f"study:{s_id}:progress",
                    f"study:{s_id}:logs",
                    f"study:{s_id}:trials",
                ]
                for k in keys_to_del:
                    purged += int(self.client.delete(k) or 0)
                for ek in find_wyolo_keys(self.client, "wyolo:errors", s_id):
                    purged += int(self.client.delete(ek) or 0)
                self.client.srem("cluster:active_tasks", s_id)
                self.client.srem("cluster:dlq:tasks", s_id)
        except Exception:
            pass

        count = len(resolved_targets)
        return {
            "status": "success",
            "purged_records": purged,
            "purged_study_count": count,
            "purged_studies_count": count,
            "message": f"Successfully purged {count} stale failed studies ({purged} Redis keys reclaimed).",
            "timestamp": datetime.now().isoformat(),
        }

    def get_workload_trends(self) -> Dict[str, Any]:
        """Analyzes historical submission traffic to identify peak operational hours."""
        hourly = {f"{h:02d}:00": 0 for h in range(24)}
        daily: Dict[str, int] = {}
        try:
            logs = self.client.lrange("cluster:audit:logs", 0, 499)
            for raw_entry in logs:
                entry = json.loads(raw_entry.decode("utf-8") if isinstance(raw_entry, bytes) else raw_entry)
                ts = entry.get("timestamp", "")
                if " " in ts:
                    date_part, time_part = ts.split(" ", 1)
                    daily[date_part] = daily.get(date_part, 0) + 1
                    hour_bucket = f"{time_part.split(':')[0]}:00"
                    if hour_bucket in hourly:
                        hourly[hour_bucket] += 1
        except Exception:
            pass

        busiest = max(hourly, key=hourly.get) if any(hourly.values()) else "14:00"
        total_events = sum(hourly.values())
        return {
            "hourly_distribution": hourly,
            "daily_distribution": daily,
            "busiest_hour": busiest,
            "total_analyzed": total_events,
            "total_analyzed_events": total_events,
            "recommendation": f"Schedule heavy hyperparameter sweeps outside of peak window ({busiest}).",
        }
