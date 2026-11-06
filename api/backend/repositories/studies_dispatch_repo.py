"""Study dispatch and test launching repository mixin."""

from datetime import datetime
import json
import uuid
from typing import Any, Dict, Optional

from backend.repositories.base_repo import get_celery_app
from .studies_lifecycle_repo import StudiesLifecycleRepoMixin

class StudiesDispatchRepoMixin(StudiesLifecycleRepoMixin):
    """Repository mixin for quick launching training tasks and task dispatching."""

    def quick_launch_test(
        self,
        worker_ip: str = "192.168.1.68",
        model: str = "yolov8n-cls.pt",
        dataset: str = "/examples/colorball.v8i.multiclass/",
        epochs: int = 1,
        priority: str = "NORMAL",
        author: str = "wisrovi",
        task: Optional[str] = None,
        imgsz: Optional[int] = None,
        batch_size: Optional[int] = None,
        fitness: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Dispatches a training task to the Celery invoker worker queue.

        Args:
        worker_ip: Operational parameter for repository execution.
        model: Operational parameter for repository execution.
        dataset: Operational parameter for repository execution.
        epochs: Operational parameter for repository execution.
        priority: Operational parameter for repository execution.
        author: Operational parameter for repository execution.
        task: Computer vision task type (detect, segment, etc.).
        imgsz: Training image resolution.
        batch_size: Training batch size.
        fitness: Fitness metric string for early stopping or Optuna.

        Returns:
            Data dictionary or typed repository result.
        """
        study_id = f"test-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        study_name = f"QuickTest-{model.split('.')[0]}-{epochs}ep"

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

        task_payload = {
            "study_id": study_id,
            "study_name": study_name,
            "model": model,
            "task": resolved_task,
            "dataset": dataset,
            "epochs": epochs,
            "imgsz": imgsz if imgsz is not None else 640,
            "batch_size": batch_size if batch_size is not None else 16,
            "fitness": resolved_fitness,
            "author": author,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "status": "queued",
            "worker_ip": worker_ip,
            "priority": priority.upper(),
        }

        self.client.set(f"study:{study_id}:config", json.dumps(task_payload))
        self.client.sadd("cluster:active_tasks", study_id)

        try:
            self.log_admin_action(
                action="DISPATCH_TASK",
                target=f"{worker_ip} (Queue: wyolo_gpu_queue)",
                details=f"Quick-launched test study '{study_name}' (Model: {model}, Priority: {priority})",
                user=author,
            )
        except Exception:
            pass

        try:
            app = get_celery_app()
            queue_name = "wyolo_gpu_queue"
            routing_key = "wyolo.task.train"
            if priority.upper() == "URGENT":
                queue_name = "wyolo_priority_queue"
                routing_key = "wyolo.task.priority"

            app.send_task(
                "train_service.tasks.train_model",
                args=[task_payload],
                queue=queue_name,
                routing_key=routing_key,
            )
        except Exception as e:
            print(f"[QUICK LAUNCH] Celery send error: {e}")

        return {
            "status": "success",
            "message": f"Task {study_id} successfully queued for worker {worker_ip} with {priority} priority.",
            "data": task_payload,
        }
