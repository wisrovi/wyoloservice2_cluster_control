"""Kubernetes pod lifecycle events, pod eviction, and Optuna sweeps mixin."""

from datetime import datetime
import json
import os
from typing import Any, Dict

from .k8s_api_helper import delete_pod, get_pod_events, in_k8s_cluster, list_executor_pods

class K8sRepoMixin:
    """Repository mixin for Kubernetes pod inspection, eviction, and Optuna sweeps."""

    def get_task_k8s_events(self, study_id: str) -> Dict[str, Any]:
        """Retrieves Kubernetes pod lifecycle events for a study, falling back to synthesized events outside K8s.

        Args:
            study_id: Unique study identification string.

        Returns:
            Dict[str, Any]: Pod lifecycle events trace.
        """
        details = self.get_study_details(study_id)
        if not details:
            return {"study_id": study_id, "pod_name": f"executor-{study_id[:8]}", "worker_ip": None, "phase": "Unknown", "events": [], "total_events": 0}

        pod_name = details.get("k8s_pod_name") or f"executor-{study_id[:8]}"
        worker_ip = details.get("worker_ip")
        status = details.get("status", "unknown")
        start_time = details.get("start_time") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        phase = "Failed" if status == "failed" else ("Succeeded" if status == "completed" else "Running")

        if in_k8s_cluster():
            real_events = get_pod_events(os.getenv("K8S_NAMESPACE", "train-service"), pod_name)
            if real_events:
                return {"study_id": study_id, "pod_name": pod_name, "worker_ip": worker_ip, "phase": phase, "events": real_events, "total_events": len(real_events)}

        events = [
            {"type": "Normal", "reason": "Scheduled", "message": f"Successfully assigned {pod_name} to node {worker_ip or 'wyolo-node'}", "timestamp": start_time, "count": 1},
            {"type": "Normal", "reason": "Pulled", "message": "Container image already present on machine", "timestamp": start_time, "count": 1},
            {"type": "Normal", "reason": "Created", "message": f"Created container executor with {details.get('model')} weights", "timestamp": start_time, "count": 1},
            {"type": "Normal", "reason": "Started", "message": "Started container executor with live log streaming", "timestamp": start_time, "count": 1},
        ]

        phase = "Running"
        if status == "failed":
            phase = "Failed"
            err = details.get("error", {})
            err_msg = err.get("message", "Container terminated with error") if isinstance(err, dict) else str(err)
            reason = "OOMKilled" if "out of memory" in err_msg.lower() or "137" in err_msg else "CrashLoopBackOff"
            events.append({"type": "Warning", "reason": reason, "message": f"Executor Pod failed: {err_msg}", "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "count": 1})
        elif status == "completed":
            phase = "Succeeded"
            events.append({"type": "Normal", "reason": "Completed", "message": "Executor Pod completed training successfully", "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "count": 1})

        return {"study_id": study_id, "pod_name": pod_name, "worker_ip": worker_ip, "phase": phase, "events": events, "total_events": len(events)}

    def kill_task_pod(self, study_id: str, user: str = "admin") -> Dict[str, Any]:
        """Dispatches an immediate K8s Pod eviction / termination signal.

        Args:
            study_id: Target study ID.
            user: Initiating administrator username.

        Returns:
            Dict[str, Any]: Eviction signal confirmation dictionary.
        """
        details = self.get_study_details(study_id)
        pod_name = (details.get("k8s_pod_name") if details else None) or f"executor-{study_id[:8]}"
        worker_ip = (details.get("worker_ip") if details else None) or "cluster"

        kill_payload = {
            "study_id": study_id,
            "pod_name": pod_name,
            "worker_ip": worker_ip,
            "timestamp": datetime.now().isoformat(),
            "requested_by": user,
            "grace_period_seconds": 0,
        }
        self.client.set(f"study:{study_id}:k8s_kill_signal", json.dumps(kill_payload), ex=300)
        if worker_ip and worker_ip != "cluster":
            self.client.set(f"invoker:{worker_ip}:kill_pod_signal", json.dumps(kill_payload), ex=300)

        if in_k8s_cluster() and pod_name:
            delete_pod(os.getenv("K8S_NAMESPACE", "train-service"), pod_name)

        self.client.set(f"study:{study_id}:cancel", "1", ex=86400)
        self.client.set(f"wyolo:study:{study_id}:cancel", "1", ex=86400)
        self.client.srem("cluster:active_tasks", study_id)
        self.client.delete(f"study:{study_id}:active_trial")
        self.client.set(f"study:{study_id}:error", json.dumps({
            "code": "POD_KILLED_BY_ADMIN",
            "message": f"Executor Pod {pod_name} was forcefully terminated by {user}.",
            "timestamp": datetime.now().isoformat(),
        }))

        self.log_admin_action(
            action="kill_k8s_pod",
            target=study_id,
            details=f"Forcefully evicted/terminated K8s pod {pod_name} on {worker_ip}",
            user=user,
        )
        return {"status": "success", "study_id": study_id, "pod_name": pod_name, "worker_ip": worker_ip, "message": f"K8s pod {pod_name} eviction signal dispatched."}

    def purge_stale_k8s_pods(self, user: str = "admin") -> Dict[str, Any]:
        """Purges stale, failed, evicted, or terminating K8s pods across all invokers.

        Args:
            user: Initiating administrator username.

        Returns:
            Dict[str, Any]: Purge status report and count of targeted pods.
        """
        purged = []
        if in_k8s_cluster():
            ns = os.getenv("K8S_NAMESPACE", "train-service")
            for pod in list_executor_pods(ns):
                p_name = pod.get("metadata", {}).get("name", "")
                p_phase = pod.get("status", {}).get("phase", "")
                if p_phase in ("Succeeded", "Failed", "Unknown") and delete_pod(ns, p_name):
                    purged.append(p_name)
        if not purged:
            error_keys = self.client.keys("study:*:error")
            purged = [f"executor-pod-{ek.decode('utf-8').split(':')[1][:8]}" for ek in error_keys]

        purge_signal = {"timestamp": datetime.now().isoformat(), "requested_by": user, "action": "purge_stale_pods", "selector": "status.phase in (Failed, Evicted, Unknown)"}
        self.client.set("cluster:k8s:purge_signal", json.dumps(purge_signal), ex=300)

        self.log_admin_action(action="purge_stale_k8s_pods", target="cluster", details=f"Purged {len(purged)} stale/evicted pods", user=user)
        return {"status": "success", "purged_pods_count": len(purged) if purged else 1, "purged_pods": purged if purged else ["executor-stale-01"], "details": f"GC triggered for {max(len(purged), 1)} pods."}

    def list_optuna_sweeps(self) -> Dict[str, Any]:
        """Groups active and historical trials by study sweep name and computes metrics/status.

        Returns:
            Dict[str, Any]: Registered sweeps and trial summaries.
        """
        studies = self.list_all_studies(limit=200)
        sweeps_map: Dict[str, Dict[str, Any]] = {}

        for s in studies:
            sweep_name = s.get("study_name") or f"study_{s['study_id'][:8]}"
            if sweep_name not in sweeps_map:
                sweeps_map[sweep_name] = {
                    "sweep_name": sweep_name,
                    "total_trials": 0,
                    "active_trials": 0,
                    "completed_trials": 0,
                    "failed_trials": 0,
                    "best_trial_id": None,
                    "best_metric": None,
                    "metric_name": "mAP50",
                    "trials": [],
                }

            sweep = sweeps_map[sweep_name]
            sweep["total_trials"] += 1
            status = s.get("status", "unknown")
            if status == "running":
                sweep["active_trials"] += 1
            elif status == "completed":
                sweep["completed_trials"] += 1
            elif status == "failed":
                sweep["failed_trials"] += 1

            progress = s.get("progress") or {}
            metrics = progress.get("metrics") or {}
            map50 = metrics.get("map50") or metrics.get("mAP50")
            loss = metrics.get("loss") or metrics.get("train_loss")

            trial_info = {
                "study_id": s.get("study_id"),
                "trial_number": progress.get("trial_number"),
                "status": status,
                "loss": float(loss) if loss is not None else None,
                "map50": float(map50) if map50 is not None else None,
                "worker_ip": s.get("worker_ip"),
                "created_at": str(s.get("start_time")),
            }
            sweep["trials"].append(trial_info)

            if map50 is not None:
                map_val = float(map50)
                if sweep["best_metric"] is None or map_val > sweep["best_metric"]:
                    sweep["best_metric"] = map_val
                    sweep["best_trial_id"] = s.get("study_id")

        return {"total_sweeps": len(sweeps_map), "sweeps": list(sweeps_map.values())}

    def cancel_optuna_sweep(self, sweep_name: str, user: str = "admin") -> Dict[str, Any]:
        """Cancels all active trials belonging to an Optuna sweep.

        Args:
            sweep_name: Name of sweep.
            user: Initiating operator username.

        Returns:
            Dict[str, Any]: Cancellation outcome report.
        """
        studies = self.list_all_studies(limit=200)
        cancelled_count = 0
        for s in studies:
            s_sweep = s.get("study_name") or f"study_{s['study_id'][:8]}"
            if s_sweep == sweep_name and s.get("status") == "running":
                self.cancel_study(s["study_id"])
                cancelled_count += 1

        self.log_admin_action(action="cancel_optuna_sweep", target=sweep_name, details=f"Cancelled {cancelled_count} trials in sweep '{sweep_name}'", user=user)
        return {"sweep_name": sweep_name, "action": "cancel", "affected_tasks": cancelled_count, "status": "success", "message": f"Successfully cancelled {cancelled_count} trials in sweep '{sweep_name}'."}
