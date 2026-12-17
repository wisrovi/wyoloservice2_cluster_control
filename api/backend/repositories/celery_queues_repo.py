"""Celery broker queue inspection and backlog telemetry mixin."""

import base64
from datetime import datetime
import json
from typing import Any, Dict, List

class CeleryQueuesRepoMixin:
    """Repository mixin for scanning Kombu broker queues and extracting pending tasks."""

    def _get_all_candidate_queues(self) -> List[str]:
        """Collects all standard Celery queues, Kombu bindings, and worker/node queues.

        Returns:
            List[str]: Combined list of queue name strings.
        """
        queue_names = ["gpus_high", "gpus_medium", "gpus_low", "wyolo_gpu_queue"]
        try:
            binding_keys = [k.decode("utf-8") for k in self.client.keys("_kombu.binding.*")]
            for bk in binding_keys:
                q_candidate = bk.replace("_kombu.binding.", "").strip()
                if q_candidate and q_candidate not in queue_names and not q_candidate.startswith("celery"):
                    queue_names.append(q_candidate)
        except Exception:
            pass

        try:
            for inv in self.list_invokers():
                ip = inv.get("worker_ip")
                if ip and ip not in queue_names:
                    queue_names.append(ip)
                hostname = inv.get("hostname")
                if hostname and hostname not in queue_names:
                    queue_names.append(hostname)
        except Exception:
            pass

        return queue_names

    def get_celery_queues(self) -> Dict[str, Any]:
        """Inspects Celery waiting queues in Redis and extracts pending training tasks.

        Returns:
            Dict[str, Any]: Aggregated dictionary with depths, pending tasks, and jam detection.
        """
        queue_names = self._get_all_candidate_queues()
        queue_depths: Dict[str, int] = {}
        all_tasks: List[Dict[str, Any]] = []

        for q_name in queue_names:
            try:
                depth = self.client.llen(q_name)
                queue_depths[q_name] = depth
                if depth > 0:
                    raw_items = self.client.lrange(q_name, 0, 50)
                    for item in raw_items:
                        try:
                            msg_dict = json.loads(item.decode("utf-8"))
                            headers = msg_dict.get("headers", {})
                            task_id = headers.get("id") or msg_dict.get("id", "unknown")
                            root_id = headers.get("root_id") or headers.get("parent_id")

                            study_name, author, model, dataset = None, None, None, None
                            epochs, batch_size, imgsz, task_type = None, None, None, None
                            fitness, n_trials, created_at = None, None, None
                            body_raw = msg_dict.get("body")
                            if body_raw:
                                try:
                                    decoded_body = base64.b64decode(body_raw).decode("utf-8", errors="ignore")
                                    body_json = json.loads(decoded_body)
                                    if isinstance(body_json, list) and len(body_json) > 0:
                                        first_arg = body_json[0]
                                        cfg = first_arg[0] if isinstance(first_arg, list) and len(first_arg) > 0 else (first_arg if isinstance(first_arg, dict) else {})
                                        model = cfg.get("model")
                                        task_type = cfg.get("task") or cfg.get("type")
                                        train_cfg = cfg.get("train", {})
                                        dataset = train_cfg.get("data")
                                        epochs = train_cfg.get("epochs")
                                        batch_size = train_cfg.get("batch")
                                        imgsz = train_cfg.get("imgsz")
                                        meta_cfg = cfg.get("metadata", {})
                                        author = meta_cfg.get("author") or meta_cfg.get("user") or cfg.get("user") or cfg.get("user_id")
                                        study_name = meta_cfg.get("study_name") or cfg.get("sweeper", {}).get("study_name") or cfg.get("study_name")
                                        created_at = meta_cfg.get("created_at") or meta_cfg.get("timestamp")
                                        sweeper_cfg = cfg.get("sweeper", {})
                                        fitness = sweeper_cfg.get("fitness")
                                        n_trials = sweeper_cfg.get("n_trials")
                                except Exception:
                                    pass

                            prio = "high" if "high" in q_name else ("medium" if "medium" in q_name else "low")
                            all_tasks.append({
                                "task_id": task_id,
                                "study_id": root_id or task_id,
                                "study_name": study_name or f"task_{task_id[:8]}",
                                "author": author or "Unknown",
                                "model": model or "yolo",
                                "dataset": dataset or "N/A",
                                "task_type": task_type or "train",
                                "epochs": epochs,
                                "batch_size": batch_size,
                                "imgsz": imgsz,
                                "fitness": fitness,
                                "n_trials": n_trials,
                                "priority": prio,
                                "queue_name": q_name,
                                "queued_at": created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            })
                        except Exception:
                            continue
            except Exception:
                queue_depths[q_name] = 0

        filtered_depths = {
            k: v for k, v in queue_depths.items()
            if not k.startswith("celeryev.") and not k.endswith(".pidbox") and k not in ["managers", "reply.celery.pidbox"]
        }
        global_keys = ["wyolo_gpu_queue", "gpus_high", "gpus_medium", "gpus_low"]
        global_queues = {k: filtered_depths.get(k, 0) for k in global_keys}
        node_queues = {k: v for k, v in filtered_depths.items() if k not in global_keys and v > 0}

        author_breakdown: Dict[str, int] = {}
        for t in all_tasks:
            auth = t.get("author") or "Unknown"
            author_breakdown[auth] = author_breakdown.get(auth, 0) + 1

        total_queued = sum(filtered_depths.values())
        invokers = self.list_invokers()
        active_workers = len([i for i in invokers if i.get("pause_state") == "active"])
        backlog_eta_minutes = round((total_queued * 35.0) / max(active_workers, 1), 1)

        jam_alert = False
        jam_reason = None
        if total_queued >= 5 and active_workers == 0:
            jam_alert = True
            jam_reason = f"Cola estancada: Hay {total_queued} tareas en cola pero todos los nodos invoker están pausados."
        elif total_queued >= 20 and active_workers <= 2:
            jam_alert = True
            jam_reason = f"Cuello de botella: {total_queued} tareas esperando con solo {active_workers} nodos activos."

        return {
            "queues": filtered_depths,
            "total_queued": total_queued,
            "tasks": all_tasks,
            "global_queues": global_queues,
            "node_queues": node_queues,
            "author_breakdown": author_breakdown,
            "backlog_eta_minutes": backlog_eta_minutes,
            "jam_alert": jam_alert,
            "jam_reason": jam_reason,
        }
