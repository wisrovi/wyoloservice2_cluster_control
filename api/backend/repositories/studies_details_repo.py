"""Study details fetching and reconstruction repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, Optional

from .base_repo import BaseRepository


class StudiesDetailsRepoMixin(BaseRepository):
    """Repository mixin for retrieving and reconstructing individual study details."""

    @staticmethod
    def _safe_json_loads(raw: Any) -> Dict[str, Any]:
        """Safely parses raw Redis bytes or string into a dictionary."""
        if not raw:
            return {}
        try:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except Exception:
            text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
            return {"message": text}

    def get_study_details(self, study_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves complete metadata, hyperparameter configuration, and metrics for a study.

        Args:
            study_id: Unique study identifier.

        Returns:
            Optional[Dict[str, Any]]: Reconstructed study dictionary or None if absent.
        """
        raw_cfg = self.client.get(f"study:{study_id}:config")
        raw_trial = self.client.get(f"study:{study_id}:active_trial")
        raw_prog = self.client.get(f"study:{study_id}:progress")
        raw_err = self.client.get(f"study:{study_id}:error")
        raw_celery = self.client.get(f"celery-task-meta-{study_id}")

        is_cancelled = bool(
            self.client.exists(f"study:{study_id}:cancel")
            or self.client.exists(f"study:{study_id}:cancelled")
            or self.client.exists(f"wyolo:study:{study_id}:cancel")
        )

        config = self._safe_json_loads(raw_cfg)
        trial_data = self._safe_json_loads(raw_trial)
        prog_data = self._safe_json_loads(raw_prog)
        err_data: Optional[Dict[str, Any]] = self._safe_json_loads(raw_err) if raw_err else None
        celery_meta = self._safe_json_loads(raw_celery)

        if not err_data:
            try:
                wyolo_err_keys = self.client.keys(f"wyolo:errors:*:{study_id}:*") or []
                if wyolo_err_keys:
                    err_data = self._safe_json_loads(self.client.get(wyolo_err_keys[-1]))
            except Exception:
                pass

        res_data: Dict[str, Any] = {}
        try:
            wyolo_res_keys = self.client.keys(f"wyolo:results:*:{study_id}:*") or []
            if wyolo_res_keys:
                res_data = self._safe_json_loads(self.client.get(wyolo_res_keys[-1]))
        except Exception:
            res_data = {}

        if (
            not config
            and not trial_data
            and not prog_data
            and not err_data
            and not res_data
            and not celery_meta
            and not is_cancelled
        ):
            return None

        train_cfg = config.get("train") if isinstance(config.get("train"), dict) else {}
        sweeper_cfg = config.get("sweeper") if isinstance(config.get("sweeper"), dict) else {}
        meta_cfg = config.get("metadata") if isinstance(config.get("metadata"), dict) else {}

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

        study_name = (
            config.get("study_name")
            or meta_cfg.get("study_name")
            or sweeper_cfg.get("study_name")
            or f"Study-{study_id[:8]}"
        )
        author = (
            config.get("author")
            or meta_cfg.get("author")
            or meta_cfg.get("user")
            or config.get("user")
            or "wisrovi"
        )
        model = str(config.get("model") or train_cfg.get("model") or "yolov8n-cls.pt")
        dataset = str(config.get("dataset") or train_cfg.get("data") or train_cfg.get("dataset") or "/examples/dataset/")
        task_type = str(config.get("task") or train_cfg.get("task") or config.get("type") or "detect")

        worker_ip = (
            trial_data.get("worker_ip")
            or prog_data.get("worker_ip")
            or res_data.get("worker_ip")
            or config.get("worker_ip")
            or meta_cfg.get("worker_ip")
        )
        destination_node = str(
            worker_ip
            or config.get("target_queue")
            or meta_cfg.get("target_queue")
            or "wyolo_gpu_queue"
        )
        invoker = str(worker_ip or destination_node)

        try:
            total_epochs = int(
                config.get("epochs")
                or config.get("total_epochs")
                or train_cfg.get("epochs")
                or prog_data.get("total_epochs")
                or 100
            )
        except (ValueError, TypeError):
            total_epochs = 100

        try:
            total_trials = int(
                config.get("total_trials")
                or sweeper_cfg.get("n_trials")
                or config.get("n_trials")
                or prog_data.get("total_trials")
                or 1
            )
        except (ValueError, TypeError):
            total_trials = 1

        raw_curr_epoch = (
            trial_data.get("epoch")
            if trial_data.get("epoch") is not None
            else (
                prog_data.get("current_epoch")
                if prog_data.get("current_epoch") is not None
                else prog_data.get("epoch")
            )
        )
        try:
            current_epoch = int(raw_curr_epoch) if raw_curr_epoch is not None else (total_epochs if status == "completed" else 0)
        except (ValueError, TypeError):
            current_epoch = total_epochs if status == "completed" else 0

        progress_pct = (
            round((current_epoch / total_epochs) * 100, 1)
            if total_epochs > 0
            else (100.0 if status == "completed" else 0.0)
        )

        metrics_src: Dict[str, Any] = {}
        for m_cand in (res_data.get("metrics"), prog_data.get("metrics"), trial_data.get("metrics")):
            if isinstance(m_cand, dict):
                metrics_src.update(m_cand)

        raw_fitness = (
            metrics_src.get("best_fitness")
            or metrics_src.get("fitness")
            or prog_data.get("best_fitness")
            or res_data.get("best_fitness")
            or res_data.get("fitness")
            or config.get("best_fitness")
        )
        raw_map50 = (
            metrics_src.get("map50")
            or metrics_src.get("mAP50")
            or metrics_src.get("metrics/mAP50(B)")
            or metrics_src.get("metrics/mAP50(M)")
            or prog_data.get("best_map50")
            or res_data.get("best_map50")
            or res_data.get("map50")
        )
        raw_loss = (
            metrics_src.get("loss")
            or metrics_src.get("train_loss")
            or prog_data.get("loss")
            or res_data.get("loss")
        )

        best_fitness = round(float(raw_fitness), 4) if raw_fitness is not None else 0.0
        best_map50 = (
            round(float(raw_map50), 4)
            if raw_map50 is not None
            else (round(best_fitness, 4) if best_fitness > 0 else 0.0)
        )
        current_loss = round(float(raw_loss), 4) if raw_loss is not None else 0.0

        eta_seconds = (
            int(max((total_epochs - current_epoch) * 3.2, 0))
            if status == "running"
            else 0
        )

        created_at = str(
            config.get("created_at")
            or meta_cfg.get("created_at")
            or meta_cfg.get("timestamp")
            or trial_data.get("start_time")
            or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        )
        start_time = str(
            trial_data.get("start_time")
            or prog_data.get("start_time")
            or created_at
        )
        completed_at = (
            res_data.get("completed_at")
            or prog_data.get("completed_at")
            or config.get("completed_at")
            or (datetime.now().strftime("%Y-%m-%d %H:%M:%S") if status in ("completed", "failed", "cancelled") else None)
        )

        trial_num = trial_data.get("trial_number") or prog_data.get("trial_number")
        progress_obj = {
            "current_epoch": current_epoch,
            "total_epochs": total_epochs,
            "percent": progress_pct,
            "current_trial": trial_num if trial_num is not None else (1 if status in ("running", "completed") else 0),
            "trial_number": trial_num,
            "total_trials": total_trials,
            "metrics": metrics_src,
        }

        k8s_pod_name = str(
            trial_data.get("pod_name")
            or config.get("k8s_pod_name")
            or f"executor-{study_id[:8]}"
        )
        phase_map = {
            "running": "Running",
            "completed": "Succeeded",
            "failed": "Failed",
            "cancelled": "Failed",
            "queued": "Pending",
        }
        k8s_pod_phase = phase_map.get(status, "Pending")
        dozzle_url = f"http://{worker_ip}:9999" if worker_ip else None

        batch_val = config.get("batch_size") or train_cfg.get("batch") or train_cfg.get("batch_size") or 16
        imgsz_val = config.get("imgsz") or train_cfg.get("imgsz") or 640
        lr0_val = config.get("lr0") or train_cfg.get("lr0") or 0.01
        lrf_val = config.get("lrf") or train_cfg.get("lrf") or 0.01
        wd_val = config.get("weight_decay") or train_cfg.get("weight_decay") or 0.0005
        warmup_val = config.get("warmup_epochs") or train_cfg.get("warmup_epochs") or 3.0
        device_val = str(config.get("device") or train_cfg.get("device") or "0")

        return {
            "study_id": study_id,
            "study_name": study_name,
            "author": author,
            "model": model,
            "task_type": task_type,
            "invoker": invoker,
            "destination_node": destination_node,
            "worker_ip": worker_ip,
            "dataset": dataset,
            "status": status,
            "current_epoch": current_epoch,
            "total_epochs": total_epochs,
            "epochs": total_epochs,
            "total_trials": total_trials,
            "progress_percent": progress_pct,
            "progress": progress_obj,
            "active_trial": trial_data or None,
            "start_time": start_time,
            "created_at": created_at,
            "completed_at": completed_at,
            "k8s_pod_name": k8s_pod_name,
            "k8s_pod_phase": k8s_pod_phase,
            "dozzle_url": dozzle_url,
            "performance": {
                "best_fitness": best_fitness,
                "current_loss": current_loss,
                "best_map50": best_map50,
                "eta_seconds": eta_seconds,
            },
            "config": {
                "batch_size": batch_val,
                "imgsz": imgsz_val,
                "lr0": lr0_val,
                "lrf": lrf_val,
                "weight_decay": wd_val,
                "warmup_epochs": warmup_val,
                "device": device_val,
            },
            "error": err_data,
        }
