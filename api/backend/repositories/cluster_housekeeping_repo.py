"""Cluster Housekeeping and Workload Analytics repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List, Optional

from .base_repo import BaseRepository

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

        return {
            "stale_failed_studies_count": len(stale_failed),
            "stale_study_ids": stale_failed[:20],
            "redis_memory_human": info_mem.get("used_memory_human", "N/A"),
            "redis_peak_memory_human": info_mem.get("used_memory_peak_human", "N/A"),
            "estimated_reclaimable_bytes": len(stale_failed) * 2048,
        }

    def purge_housekeeping_studies(
        self, target_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Purges orphaned state records and stale failed studies from Redis.

        Args:
        target_ids: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        purged = 0
        try:
            if not target_ids:
                error_keys = self.client.keys("study:*:error")
                target_ids = [k.decode("utf-8").split(":")[1] for k in error_keys]

            for s_id in target_ids:
                keys_to_del = [
                    f"study:{s_id}:error",
                    f"study:{s_id}:cancelled",
                    f"study:{s_id}:active_trial",
                ]
                for k in keys_to_del:
                    purged += self.client.delete(k)
        except Exception:
            pass

        return {
            "status": "success",
            "purged_records": purged,
            "purged_study_count": len(target_ids or []),
            "timestamp": datetime.now().isoformat(),
        }

    def get_workload_trends(self) -> Dict[str, Any]:
        """Analyzes historical submission traffic to identify peak operational hours."""
        hourly = {f"{h:02d}:00": 0 for h in range(24)}
        try:
            logs = self.client.lrange("cluster:audit:logs", 0, 499)
            for raw_entry in logs:
                entry = json.loads(raw_entry.decode("utf-8") if isinstance(raw_entry, bytes) else raw_entry)
                ts = entry.get("timestamp", "")
                if " " in ts:
                    time_part = ts.split(" ")[1]
                    hour_bucket = f"{time_part.split(':')[0]}:00"
                    if hour_bucket in hourly:
                        hourly[hour_bucket] += 1
        except Exception:
            pass

        busiest = max(hourly, key=hourly.get) if any(hourly.values()) else "14:00"
        return {
            "hourly_distribution": hourly,
            "busiest_hour": busiest,
            "total_analyzed_events": sum(hourly.values()),
            "recommendation": f"Schedule heavy hyperparameter sweeps outside of peak window ({busiest}).",
        }
