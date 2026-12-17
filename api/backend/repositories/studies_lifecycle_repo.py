"""Study cancellation and trials metrics repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List

from .base_repo import BaseRepository, get_celery_app
from .studies_metrics_helper import (
    OBJECTIVE_METRIC_KEYS,
    extract_first_float,
    find_wyolo_keys,
    safe_json_loads,
)


class StudiesLifecycleRepoMixin(BaseRepository):
    """Repository mixin for study cancellation and Optuna trial metrics retrieval."""

    @staticmethod
    def _normalize_trial_entry(entry: Dict[str, Any], idx: int) -> Dict[str, Any]:
        """Normalizes a trial metric entry so UI and API consumers have consistent keys.

        Args:
            entry: Raw trial dictionary.
            idx: 1-based fallback trial index.

        Returns:
            Dict[str, Any]: Normalized Optuna trial metric dictionary.
        """
        t_num = entry.get("trial_number") if entry.get("trial_number") is not None else entry.get("trial", idx)
        metrics = entry.get("metrics") if isinstance(entry.get("metrics"), dict) else {}
        val = extract_first_float([entry, metrics], OBJECTIVE_METRIC_KEYS)
        score = round(float(val), 4) if val is not None else 0.0
        params = dict(entry.get("params")) if isinstance(entry.get("params"), dict) else {}
        if not params:
            for pk in ("lr", "lr0", "batch_size", "batch", "imgsz", "optimizer", "weight_decay"):
                if pk in entry and entry[pk] is not None:
                    params[pk] = entry[pk]
        state = str(entry.get("state") or entry.get("status") or "COMPLETE").upper()
        return {
            "trial": int(t_num),
            "trial_number": int(t_num),
            "value": score,
            "fitness": score,
            "loss": round(float(entry.get("loss") or metrics.get("loss") or 0.0), 4),
            "state": state,
            "params": params,
            "timestamp": entry.get("timestamp") or datetime.now().isoformat(),
        }

    def get_study_trials_metrics(self, study_id: str) -> List[Dict[str, Any]]:
        """Returns Optuna trials metrics for hyperparameter optimization visualization.

        Reads `study:{study_id}:trials`, `study:{study_id}:progress`, and
        `wyolo:results:*` (Hash or String) from Redis.

        Args:
            study_id: Unique study identifier.

        Returns:
            List[Dict[str, Any]]: Normalized trial metric entries.
        """
        trials: List[Dict[str, Any]] = []
        raw_trials = self.client.get(f"study:{study_id}:trials")
        if raw_trials:
            try:
                parsed = json.loads(raw_trials.decode("utf-8") if isinstance(raw_trials, bytes) else str(raw_trials))
                if isinstance(parsed, list):
                    for idx, item in enumerate(parsed, start=1):
                        if isinstance(item, dict):
                            trials.append(self._normalize_trial_entry(item, idx))
            except Exception:
                pass

        if not trials:
            prog = safe_json_loads(self.client.get(f"study:{study_id}:progress"))
            if isinstance(prog.get("trials"), list):
                for idx, item in enumerate(prog["trials"], start=1):
                    if isinstance(item, dict):
                        trials.append(self._normalize_trial_entry(item, idx))
            elif prog.get("metrics") or prog.get("best_fitness") is not None:
                metrics = prog.get("metrics") if isinstance(prog.get("metrics"), dict) else {}
                val = extract_first_float([metrics, prog], OBJECTIVE_METRIC_KEYS) or 0.0
                trials.append(
                    self._normalize_trial_entry(
                        {
                            "trial_number": prog.get("trial_number", 1) or 1,
                            "value": val,
                            "loss": metrics.get("loss", 0.0),
                            "state": "RUNNING" if prog.get("status") == "running" else "COMPLETE",
                            "params": prog.get("params") if isinstance(prog.get("params"), dict) else {},
                        },
                        1,
                    )
                )

        if not trials:
            cfg = safe_json_loads(self.client.get(f"study:{study_id}:config"))
            sweeper_cfg = cfg.get("sweeper") if isinstance(cfg.get("sweeper"), dict) else {}
            study_name = cfg.get("study_name") or sweeper_cfg.get("study_name")
            res_keys = find_wyolo_keys(self.client, "wyolo:results", study_id, study_name)
            for idx, rk in enumerate(res_keys, start=1):
                res_obj = safe_json_loads(self.read_wyolo_key(rk, "results"))
                if res_obj:
                    trials.append(self._normalize_trial_entry(res_obj, idx))

        return trials

    def cancel_study(self, study_id: str) -> bool:
        """Sends abort signal to cancel a running study and revokes active GPU trial tasks.

        Never sends `terminate=True` to manager orchestrator nodes (`NAS_Train_service`
        or `neuralforge-manager`), targeting only invoker workers.

        Args:
            study_id: Unique study identifier.

        Returns:
            bool: True if study existed and cancellation signals were written, False otherwise.
        """
        raw_trial = self.client.get(f"study:{study_id}:active_trial")
        trial_data = safe_json_loads(raw_trial)
        has_study = bool(
            raw_trial
            or self.client.exists(f"study:{study_id}:config")
            or self.client.exists(f"study:{study_id}:progress")
            or find_wyolo_keys(self.client, "wyolo:request", study_id)
            or (study_id.encode("utf-8") in (self.client.smembers("cluster:active_tasks") or set()))
        )
        if not has_study:
            return False

        trial_task_id = str(
            trial_data.get("task_id") or trial_data.get("trial_id") or trial_data.get("celery_task_id") or ""
        ).strip()

        self.client.set(f"study:{study_id}:cancel", "1", ex=86400)
        self.client.set(f"wyolo:study:{study_id}:cancel", "1", ex=86400)
        self.client.set(f"study:{study_id}:cancelled", "1", ex=86400)
        if trial_task_id:
            self.client.set(f"wyolo:task:{trial_task_id}:cancel", "1", ex=86400)
            self.client.set(f"task:{trial_task_id}:cancel", "1", ex=86400)
        self.client.delete(f"study:{study_id}:active_trial")
        self.client.srem("cluster:active_tasks", study_id)

        self.client.publish(
            "cluster:control:cancellations",
            json.dumps({"action": "cancel", "study_id": study_id, "task_id": trial_task_id or None, "timestamp": datetime.now().isoformat()}),
        )

        try:
            app = get_celery_app()
            insp = app.control.inspect(timeout=1.0)
            ping_resp = insp.ping() or {}
            invoker_destinations = [
                w_name
                for w_name in ping_resp.keys()
                if "nas_train_service" not in w_name.lower()
                and "neuralforge-manager" not in w_name.lower()
                and "managers" not in w_name.lower()
            ]
            task_ids_to_revoke = [study_id]
            if trial_task_id and trial_task_id != study_id:
                task_ids_to_revoke.append(trial_task_id)

            for tid in task_ids_to_revoke:
                if invoker_destinations:
                    app.control.revoke(tid, destination=invoker_destinations, terminate=True, signal="SIGTERM")
                else:
                    app.control.revoke(tid, terminate=False)
        except Exception:
            pass

        return True
