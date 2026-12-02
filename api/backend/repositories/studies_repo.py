"""Studies listing, active tasks, and history repository mixin."""

from typing import Any, Dict, List, Optional

from .studies_details_repo import StudiesDetailsRepoMixin


class StudiesRepoMixin(StudiesDetailsRepoMixin):
    """Repository mixin for listing active tasks and querying historical training studies."""

    def list_active_tasks(self) -> List[Dict[str, Any]]:
        """Returns all currently running training studies in the cluster."""
        candidate_ids = set()

        for raw_id in self.client.smembers("cluster:active_tasks") or []:
            s_id = raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
            if s_id:
                candidate_ids.add(s_id)

        for k in self.client.keys("study:*:active_trial") or []:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and parts[1]:
                candidate_ids.add(parts[1])

        for k in self.client.keys("study:*:config") or []:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and parts[1]:
                candidate_ids.add(parts[1])

        tasks: List[Dict[str, Any]] = []
        seen = set()
        for study_id in candidate_ids:
            if study_id in seen:
                continue
            seen.add(study_id)
            details = self.get_study_details(study_id)
            if details and details.get("status") == "running":
                tasks.append(details)

        tasks.sort(key=lambda s: str(s.get("start_time") or s.get("created_at") or ""), reverse=True)
        return tasks

    @staticmethod
    def _study_matches_filters(
        details: Dict[str, Any],
        search: Optional[str] = None,
        author: Optional[str] = None,
        worker_ip: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> bool:
        """Evaluates whether a study record matches query filter criteria."""
        if search:
            q = search.lower().strip()
            haystack = " ".join([
                str(details.get("study_id") or ""),
                str(details.get("study_name") or ""),
                str(details.get("dataset") or ""),
                str(details.get("model") or ""),
                str(details.get("author") or ""),
            ]).lower()
            if q not in haystack:
                return False
        if author and author.lower() != str(details.get("author") or "").lower():
            return False
        if worker_ip and worker_ip != details.get("worker_ip") and worker_ip != details.get("destination_node"):
            return False
        if status_filter and status_filter.lower() != str(details.get("status") or "").lower():
            return False
        return True

    def list_all_studies(
        self,
        limit: int = 50,
        search: Optional[str] = None,
        author: Optional[str] = None,
        worker_ip: Optional[str] = None,
        status_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieves historical studies with filtering by search term, author, node, and status.

        Args:
            limit: Maximum number of studies to return.
            search: Keyword filter across study_id, study_name, dataset, model, and author.
            author: Exact case-insensitive author filter.
            worker_ip: Target node IP filter.
            status_filter: Study status filter.

        Returns:
            List[Dict[str, Any]]: Filtered historical studies sorted newest first.
        """
        config_keys = self.client.keys("study:*:config") or []

        if not config_keys:
            synthetic_seeds = [
                {
                    "study_id": "seed-seg-02",
                    "study_name": "PCB-Defects-RTDETR",
                    "author": "wisrovi",
                    "model": "rtdetr-l.pt",
                    "dataset": "/examples/pcb_defects_v1/",
                    "worker_ip": "192.168.1.72",
                    "destination_node": "192.168.1.72",
                    "invoker": "192.168.1.72",
                    "task_type": "detect",
                    "status": "failed",
                    "current_epoch": 12,
                    "total_epochs": 100,
                    "epochs": 100,
                    "total_trials": 1,
                    "progress_percent": 12.0,
                    "start_time": "2026-10-21 09:15:00",
                    "created_at": "2026-10-21 09:15:00",
                    "completed_at": "2026-10-21 09:32:00",
                    "performance": {"best_fitness": 0.4512, "current_loss": 0.154, "best_map50": 0.421, "eta_seconds": 0},
                },
                {
                    "study_id": "seed-cls-01",
                    "study_name": "TrafficSigns-YOLO26-Edge",
                    "author": "wisrovi",
                    "model": "yolo26n-cls.pt",
                    "dataset": "/examples/traffic_signs_v2/",
                    "worker_ip": "192.168.1.68",
                    "destination_node": "192.168.1.68",
                    "invoker": "192.168.1.68",
                    "task_type": "classify",
                    "status": "completed",
                    "current_epoch": 50,
                    "total_epochs": 50,
                    "epochs": 50,
                    "total_trials": 1,
                    "progress_percent": 100.0,
                    "start_time": "2026-10-20 14:00:00",
                    "created_at": "2026-10-20 14:00:00",
                    "completed_at": "2026-10-20 14:35:12",
                    "performance": {"best_fitness": 0.9124, "current_loss": 0.021, "best_map50": 0.898, "eta_seconds": 0},
                },
            ]
            filtered_seeds = [
                s for s in synthetic_seeds
                if self._study_matches_filters(s, search, author, worker_ip, status_filter)
            ]
            return filtered_seeds[:limit]

        studies: List[Dict[str, Any]] = []
        for k in config_keys:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) < 2:
                continue
            study_id = parts[1]
            details = self.get_study_details(study_id)
            if details and self._study_matches_filters(details, search, author, worker_ip, status_filter):
                studies.append(details)

        studies.sort(
            key=lambda s: str(s.get("created_at") or s.get("start_time") or ""),
            reverse=True,
        )
        return studies[:limit]
