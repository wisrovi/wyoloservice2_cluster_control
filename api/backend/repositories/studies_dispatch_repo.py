"""Study dispatch and test launching repository mixin."""

from datetime import datetime, timedelta
import json
import uuid
from typing import Any, Dict, Optional

from backend.repositories.base_repo import get_celery_app
from .studies_lifecycle_repo import StudiesLifecycleRepoMixin


class StudiesDispatchRepoMixin(StudiesLifecycleRepoMixin):
    """Repository mixin for quick launching training tasks and task dispatching."""

    def quick_launch_test(
        self,
        worker_ip: Optional[str] = None,
        model: str = "yolov8n-cls.pt",
        dataset: str = "/examples/colorball.v8i.multiclass/",
        epochs: int = 1,
        priority: str = "NORMAL",
        author: str = "wisrovi",
        task: Optional[str] = None,
        imgsz: Optional[int] = None,
        batch_size: Optional[int] = None,
        fitness: Optional[str] = None,
        study_name: Optional[str] = None,
        start_not_before: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dispatches a training task to the Celery invoker worker queue.

        Args:
            worker_ip: Optional explicit target invoker IP; routes to priority queue if omitted.
            model: Model checkpoint name.
            dataset: Dataset directory or data.yaml path.
            epochs: Training epochs count.
            priority: Priority tier ('URGENT', 'NORMAL', 'BATCH').
            author: Operator username dispatching the run.
            task: Computer vision task type (detect, segment, classify, pose, obb).
            imgsz: Training image resolution.
            batch_size: Training batch size.
            fitness: Fitness metric string for early stopping or Optuna.
            study_name: Custom study name override.
            start_not_before: Optional HH:MM or ISO timestamp deferring execution via Celery ETA.

        Returns:
            Dict[str, Any]: Dispatch status, target queue, and full task payload.
        """
        study_id = f"test-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        resolved_study_name = (
            study_name.strip()
            if study_name and study_name.strip()
            else f"QuickTest-{model.split('.')[0]}-{epochs}ep"
        )

        resolved_task = task
        if resolved_task is None:
            if "-seg" in model:
                resolved_task = "segment"
            elif "-pose" in model:
                resolved_task = "pose"
            elif "-obb" in model:
                resolved_task = "obb"
            elif "-cls" in model:
                resolved_task = "classify"
            else:
                resolved_task = "detect"

        resolved_fitness = fitness
        if resolved_fitness is None:
            if resolved_task == "segment":
                resolved_fitness = "metrics/mAP50(M)"
            elif resolved_task == "classify":
                resolved_fitness = "metrics/accuracy_top1"
            elif resolved_task == "pose":
                resolved_fitness = "metrics/mAP50(P)"
            else:
                resolved_fitness = "metrics/mAP50(B)"

        clean_ip: Optional[str] = None
        if worker_ip and worker_ip.strip() and worker_ip.strip().lower() not in ("auto", "public", "all", "any", "none"):
            clean_ip = worker_ip.strip()

        prio_upper = (priority or "NORMAL").upper()
        if clean_ip:
            target_queue = clean_ip
        elif prio_upper in ("URGENT", "HIGH"):
            target_queue = "gpus_high"
        elif prio_upper in ("BATCH", "LOW"):
            target_queue = "gpus_low"
        else:
            target_queue = "gpus_medium"

        resolved_imgsz = imgsz if imgsz is not None else 640
        resolved_batch = batch_size if batch_size is not None else 16
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        task_payload = {
            "type": "yolo",
            "study_id": study_id,
            "study_name": resolved_study_name,
            "model": model,
            "task": resolved_task,
            "dataset": dataset,
            "epochs": epochs,
            "imgsz": resolved_imgsz,
            "batch_size": resolved_batch,
            "fitness": resolved_fitness,
            "author": author,
            "created_at": now_str,
            "status": "queued",
            "worker_ip": clean_ip,
            "target_queue": target_queue,
            "priority": prio_upper,
            "start_not_before": start_not_before,
            "train": {
                "model": model,
                "task": resolved_task,
                "data": dataset,
                "epochs": epochs,
                "imgsz": resolved_imgsz,
                "batch": resolved_batch,
            },
            "sweeper": {
                "study_name": resolved_study_name,
                "fitness": resolved_fitness,
                "n_trials": 1,
            },
            "metadata": {
                "study_id": study_id,
                "study_name": resolved_study_name,
                "author": author,
                "user": author,
                "created_at": now_str,
                "priority": prio_upper,
                "target_queue": target_queue,
            },
        }

        self.client.set(f"study:{study_id}:config", json.dumps(task_payload))
        self.client.sadd("cluster:active_tasks", study_id)

        try:
            self.log_admin_action(
                action="DISPATCH_TASK",
                target=f"{clean_ip or 'public'} (Queue: {target_queue})",
                details=f"Quick-launched study '{resolved_study_name}' (Model: {model}, Priority: {prio_upper})",
                user=author,
            )
        except Exception:
            pass

        eta_dt = None
        if start_not_before and start_not_before.strip():
            now_dt = datetime.now().astimezone()
            try:
                t_parsed = datetime.strptime(start_not_before.strip(), "%H:%M")
                cand_dt = now_dt.replace(hour=t_parsed.hour, minute=t_parsed.minute, second=0, microsecond=0)
                if cand_dt <= now_dt:
                    cand_dt += timedelta(days=1)
                eta_dt = cand_dt
            except ValueError:
                try:
                    eta_dt = datetime.fromisoformat(start_not_before.strip())
                except Exception:
                    eta_dt = None

        try:
            app = get_celery_app()
            send_kwargs: Dict[str, Any] = {
                "args": [task_payload],
                "queue": target_queue,
                "task_id": study_id,
            }
            if eta_dt is not None:
                send_kwargs["eta"] = eta_dt
            app.send_task("tasks.train_on_gpu_simple", **send_kwargs)
        except Exception as e:
            print(f"[QUICK LAUNCH] Celery send error: {e}")

        return {
            "status": "success",
            "target_queue": target_queue,
            "message": f"Task {study_id} successfully queued on '{target_queue}' with {prio_upper} priority.",
            "data": task_payload,
        }
