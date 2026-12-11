"""Study details fetching and reconstruction repository mixin."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from .base_repo import BaseRepository
from .studies_metrics_helper import (
    MAP50_METRIC_KEYS,
    OBJECTIVE_METRIC_KEYS,
    extract_first_float,
    find_wyolo_keys,
    parse_eta_info,
    safe_json_loads,
)


class StudiesDetailsRepoMixin(BaseRepository):
    """Repository mixin for retrieving and reconstructing individual study details."""

    @staticmethod
    def _safe_json_loads(raw: Any) -> Dict[str, Any]:
        """Safely parses raw Redis bytes or string into a dictionary.

        Args:
            raw: Raw Redis value.

        Returns:
            Dict[str, Any]: Parsed dictionary.
        """
        return safe_json_loads(raw)

    def get_study_details(
        self,
        study_id: str,
        _wyolo_index: Optional[Dict[str, Dict[str, List[str]]]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Retrieves complete metadata, hyperparameter configuration, and metrics for a study.

        Args:
            study_id: Unique study identifier.
            _wyolo_index: Optional pre-indexed map of `{prefix: {token: [redis_keys]}}` to avoid repeated KEYS scans.

        Returns:
            Optional[Dict[str, Any]]: Reconstructed study dictionary or None if absent.
        """
        def _lookup_wyolo(prefix: str, s_id: str, s_name: Optional[str] = None) -> List[str]:
            if _wyolo_index is not None:
                bucket = _wyolo_index.get(prefix, {})
                found = set(bucket.get(s_id, []))
                if s_name and s_name != s_id:
                    found.update(bucket.get(s_name, []))
                return sorted(found)
            return find_wyolo_keys(self.client, prefix, s_id, s_name)

        config = safe_json_loads(self.client.get(f"study:{study_id}:config"))
        if not config:
            req_keys = _lookup_wyolo("wyolo:request", study_id)
            if req_keys:
                config = safe_json_loads(self.read_wyolo_key(req_keys[-1], "config"))

        trial_data = safe_json_loads(self.client.get(f"study:{study_id}:active_trial"))
        prog_data = safe_json_loads(self.client.get(f"study:{study_id}:progress"))
        raw_err = self.client.get(f"study:{study_id}:error")
        err_data: Optional[Dict[str, Any]] = safe_json_loads(raw_err) if raw_err else None
        celery_meta = safe_json_loads(self.client.get(f"celery-task-meta-{study_id}"))

        is_cancelled = bool(
            self.client.exists(f"study:{study_id}:cancel")
            or self.client.exists(f"study:{study_id}:cancelled")
            or self.client.exists(f"wyolo:study:{study_id}:cancel")
        )

        sweeper_cfg = config.get("sweeper") if isinstance(config.get("sweeper"), dict) else {}
        meta_cfg = config.get("metadata") if isinstance(config.get("metadata"), dict) else {}
        cfg_study_name = config.get("study_name") or meta_cfg.get("study_name") or sweeper_cfg.get("study_name")

        if not err_data:
            err_keys = _lookup_wyolo("wyolo:errors", study_id, cfg_study_name)
            if err_keys:
                raw_wyolo_err = self.read_wyolo_key(err_keys[-1], "error")
                if raw_wyolo_err:
                    err_data = safe_json_loads(raw_wyolo_err)

        res_data: Dict[str, Any] = {}
        res_keys = _lookup_wyolo("wyolo:results", study_id, cfg_study_name)
        if res_keys:
            res_data = safe_json_loads(self.read_wyolo_key(res_keys[-1], "results"))

        if not any((config, trial_data, prog_data, err_data, res_data, celery_meta, is_cancelled)):
            return None

        train_cfg = config.get("train") if isinstance(config.get("train"), dict) else {}
        celery_status = str(celery_meta.get("status") or "").upper()
        cfg_status = str(config.get("status") or "").lower()
        prog_status = str(prog_data.get("status") or "").lower()

        if is_cancelled or celery_status == "REVOKED" or cfg_status == "cancelled":
            status = "cancelled"
        elif err_data or celery_status == "FAILURE" or cfg_status == "failed" or prog_status == "failed":
            status = "failed"
        elif trial_data or celery_status == "STARTED" or prog_status == "running" or cfg_status == "running":
            status = "running"
        elif res_data or celery_status == "SUCCESS" or cfg_status == "completed" or prog_status == "completed":
            status = "completed"
        else:
            status = "queued"

        study_name = str(cfg_study_name or f"Study-{study_id[:8]}")
        author = str(config.get("author") or meta_cfg.get("author") or meta_cfg.get("user") or config.get("user") or "wisrovi")
        model = str(config.get("model") or train_cfg.get("model") or "yolov8n-cls.pt")
        dataset = str(config.get("dataset") or train_cfg.get("data") or train_cfg.get("dataset") or "/examples/dataset/")
        task_type = str(config.get("task") or train_cfg.get("task") or config.get("type") or "detect")

        worker_ip = (
            trial_data.get("worker_ip") or prog_data.get("worker_ip") or res_data.get("worker_ip")
            or config.get("worker_ip") or meta_cfg.get("worker_ip")
        )
        destination_node = str(worker_ip or config.get("target_queue") or meta_cfg.get("target_queue") or "wyolo_gpu_queue")

        try:
            total_epochs = int(config.get("epochs") or config.get("total_epochs") or train_cfg.get("epochs") or prog_data.get("total_epochs") or 100)
        except (ValueError, TypeError):
            total_epochs = 100
        try:
            total_trials = int(config.get("total_trials") or sweeper_cfg.get("n_trials") or config.get("n_trials") or prog_data.get("total_trials") or 1)
        except (ValueError, TypeError):
            total_trials = 1

        raw_curr = trial_data.get("epoch") if trial_data.get("epoch") is not None else (
            prog_data.get("current_epoch") if prog_data.get("current_epoch") is not None else prog_data.get("epoch")
        )
        try:
            current_epoch = int(raw_curr) if raw_curr is not None else (total_epochs if status == "completed" else 0)
        except (ValueError, TypeError):
            current_epoch = total_epochs if status == "completed" else 0

        progress_pct = round((current_epoch / total_epochs) * 100, 1) if total_epochs > 0 else (100.0 if status == "completed" else 0.0)
        epoch_progress = f"{current_epoch}/{total_epochs}" if total_epochs > 0 else ""

        metrics_src: Dict[str, Any] = {}
        for m_cand in (res_data.get("metrics"), prog_data.get("metrics"), trial_data.get("metrics")):
            if isinstance(m_cand, dict):
                metrics_src.update(m_cand)

        sources = [metrics_src, res_data, prog_data, config]
        raw_fitness = extract_first_float(sources, OBJECTIVE_METRIC_KEYS)
        raw_map50 = extract_first_float(sources, MAP50_METRIC_KEYS)
        raw_loss = extract_first_float([metrics_src, prog_data, res_data], ("loss", "train_loss"))

        best_fitness = round(raw_fitness, 4) if raw_fitness is not None else 0.0
        best_map50 = round(raw_map50, 4) if raw_map50 is not None else (best_fitness if best_fitness > 0 else 0.0)
        current_loss = round(raw_loss, 4) if raw_loss is not None else 0.0
        eta_seconds, eta_val = parse_eta_info(prog_data, trial_data, total_epochs, current_epoch, status)

        created_at = str(config.get("created_at") or meta_cfg.get("created_at") or meta_cfg.get("timestamp") or trial_data.get("start_time") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        start_time = str(trial_data.get("start_time") or prog_data.get("start_time") or created_at)
        completed_at = res_data.get("completed_at") or prog_data.get("completed_at") or config.get("completed_at") or (datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status in ("completed", "failed", "cancelled") else None)

        trial_num = trial_data.get("trial_number") if trial_data.get("trial_number") is not None else prog_data.get("trial_number")
        raw_comp_trials = prog_data.get("completed_trials")
        if raw_comp_trials is not None:
            completed_trials = int(raw_comp_trials)
        elif status == "completed":
            completed_trials = total_trials
        elif trial_num is not None and status == "running":
            completed_trials = max(int(trial_num) - 1, 0)
        else:
            completed_trials = len(res_keys) if res_keys else 0

        trial_details = trial_data.get("details") if isinstance(trial_data.get("details"), dict) else {}
        k8s_pod_name = str(
            trial_data.get("pod_name") or trial_data.get("k8s_pod_name") or trial_details.get("pod_name")
            or prog_data.get("pod_name") or config.get("k8s_pod_name") or f"executor-{study_id[:8]}"
        )
        phase_map = {"running": "Running", "completed": "Succeeded", "failed": "Failed", "cancelled": "Failed", "queued": "Pending"}

        return {
            "study_id": study_id,
            "study_name": study_name,
            "author": author,
            "model": model,
            "task_type": task_type,
            "invoker": str(worker_ip or destination_node),
            "destination_node": destination_node,
            "worker_ip": worker_ip,
            "dataset": dataset,
            "status": status,
            "current_epoch": current_epoch,
            "total_epochs": total_epochs,
            "epochs": total_epochs,
            "epoch_progress": epoch_progress,
            "total_trials": total_trials,
            "progress_percent": progress_pct,
            "eta": eta_val,
            "progress": {
                "current_epoch": current_epoch,
                "total_epochs": total_epochs,
                "percent": progress_pct,
                "completed_trials": completed_trials,
                "current_trial": trial_num if trial_num is not None else (1 if status in ("running", "completed") else 0),
                "trial_number": trial_num,
                "total_trials": total_trials,
                "eta": eta_val,
                "metrics": metrics_src,
            },
            "active_trial": trial_data or None,
            "start_time": start_time,
            "created_at": created_at,
            "completed_at": completed_at,
            "k8s_pod_name": k8s_pod_name,
            "k8s_pod_phase": phase_map.get(status, "Pending"),
            "dozzle_url": f"http://{worker_ip}:8888" if worker_ip else None,
            "performance": {"best_fitness": best_fitness, "current_loss": current_loss, "best_map50": best_map50, "eta_seconds": eta_seconds},
            "config": {
                "batch_size": config.get("batch_size") or train_cfg.get("batch") or train_cfg.get("batch_size") or 16,
                "imgsz": config.get("imgsz") or train_cfg.get("imgsz") or 640,
                "lr0": config.get("lr0") or train_cfg.get("lr0") or 0.01,
                "lrf": config.get("lrf") or train_cfg.get("lrf") or 0.01,
                "weight_decay": config.get("weight_decay") or train_cfg.get("weight_decay") or 0.0005,
                "warmup_epochs": config.get("warmup_epochs") or train_cfg.get("warmup_epochs") or 3.0,
                "device": str(config.get("device") or train_cfg.get("device") or "0"),
            },
            "error": err_data,
        }
