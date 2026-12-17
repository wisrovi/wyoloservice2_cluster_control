"""Studies listing, active tasks, and history repository mixin."""

from typing import Any, Dict, List, Optional

from .studies_details_repo import StudiesDetailsRepoMixin
from .studies_metrics_helper import extract_study_id_from_wyolo_key, safe_json_loads


class StudiesRepoMixin(StudiesDetailsRepoMixin):
    """Repository mixin for listing active tasks and querying historical training studies."""

    def list_active_tasks(self) -> List[Dict[str, Any]]:
        """Returns all currently running training studies in the cluster.

        Returns:
            List[Dict[str, Any]]: Active running studies sorted newest first.
        """
        direct_ids = set()

        for raw_id in self.client.smembers("cluster:active_tasks") or []:
            s_id = raw_id.decode("utf-8") if isinstance(raw_id, bytes) else str(raw_id)
            if s_id:
                direct_ids.add(s_id)

        for k in self.client.keys("study:*:active_trial") or []:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and parts[1]:
                direct_ids.add(parts[1])

        candidate_ids = set(direct_ids)
        for k in self.client.keys("study:*:config") or []:
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and parts[1] and parts[1] not in direct_ids:
                s_id = parts[1]
                prog = safe_json_loads(self.client.get(f"study:{s_id}:progress"))
                cfg = safe_json_loads(self.client.get(f"study:{s_id}:config"))
                c_meta = safe_json_loads(self.client.get(f"celery-task-meta-{s_id}"))
                if (
                    str(prog.get("status") or "").lower() == "running"
                    or str(cfg.get("status") or "").lower() == "running"
                    or str(c_meta.get("status") or "").upper() == "STARTED"
                ):
                    candidate_ids.add(s_id)

        tasks: List[Dict[str, Any]] = []
        for study_id in candidate_ids:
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
        study_ids: set[str] = set()
        for k in (self.client.keys("study:*:config") or []):
            k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
            parts = k_str.split(":")
            if len(parts) >= 2 and parts[1]:
                study_ids.add(parts[1])

        wyolo_index: Dict[str, Dict[str, List[str]]] = {
            "wyolo:request": {},
            "wyolo:results": {},
            "wyolo:errors": {},
        }
        for pattern in ("wyolo:request:*", "wyolo:results:*", "wyolo:errors:*"):
            prefix = pattern[:-2]
            bucket = wyolo_index[prefix]
            for k in (self.client.keys(pattern) or []):
                k_str = k.decode("utf-8") if isinstance(k, bytes) else str(k)
                s_id = extract_study_id_from_wyolo_key(k_str)
                if s_id:
                    study_ids.add(s_id)
                    bucket.setdefault(s_id, []).append(k_str)
                for seg in k_str.split(":")[2:]:
                    if seg and seg != s_id:
                        bucket.setdefault(seg, []).append(k_str)

        if not study_ids:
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
                    "epoch_progress": "12/100",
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
                    "epoch_progress": "50/50",
                    "total_trials": 1,
                    "progress_percent": 100.0,
                    "start_time": "2026-10-20 14:00:00",
                    "created_at": "2026-10-20 14:00:00",
                    "completed_at": "2026-10-20 14:35:12",
                    "performance": {"best_fitness": 0.9124, "current_loss": 0.021, "best_map50": 0.898, "eta_seconds": 0},
                },
            ]
            return [
                s for s in synthetic_seeds
                if self._study_matches_filters(s, search, author, worker_ip, status_filter)
            ][:limit]

        studies: List[Dict[str, Any]] = []
        seen_canonical_ids: set[str] = set()
        for s_id in study_ids:
            details = self.get_study_details(s_id, _wyolo_index=wyolo_index)
            if not details:
                continue
            canon_id = str(details.get("study_id") or s_id)
            if canon_id in seen_canonical_ids:
                continue
            seen_canonical_ids.add(canon_id)
            if self._study_matches_filters(details, search, author, worker_ip, status_filter):
                studies.append(details)

        studies.sort(key=lambda s: str(s.get("created_at") or s.get("start_time") or ""), reverse=True)
        return studies[:limit]
