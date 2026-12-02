"""Study cancellation and trials metrics repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List

from .base_repo import BaseRepository, get_celery_app


class StudiesLifecycleRepoMixin(BaseRepository):
    """Repository mixin for study cancellation and Optuna trial metrics retrieval."""

    @staticmethod
    def _normalize_trial_entry(entry: Dict[str, Any], idx: int) -> Dict[str, Any]:
        """Normalizes a trial metric entry so UI and API consumers have consistent keys."""
        t_num = entry.get("trial_number") if entry.get("trial_number") is not None else entry.get("trial", idx)
        val = (
            entry.get("value")
            if entry.get("value") is not None
            else (
                entry.get("fitness")
                if entry.get("fitness") is not None
                else entry.get("best_fitness", 0.0)
            )
        )
        params = entry.get("params") if isinstance(entry.get("params"), dict) else {}
        if not params:
            for pk in ("lr", "lr0", "batch_size", "batch", "imgsz", "optimizer"):
                if pk in entry and entry[pk] is not None:
                    params[pk] = entry[pk]
        state = str(entry.get("state") or entry.get("status") or "COMPLETE").upper()
        return {
            "trial": int(t_num),
            "trial_number": int(t_num),
            "value": round(float(val), 4) if val is not None else 0.0,
            "fitness": round(float(val), 4) if val is not None else 0.0,
            "loss": round(float(entry.get("loss", 0.0) or 0.0), 4),
            "state": state,
            "params": params,
            "timestamp": entry.get("timestamp") or datetime.now().isoformat(),
        }

    def get_study_trials_metrics(self, study_id: str) -> List[Dict[str, Any]]:
        """Returns Optuna trials metrics for hyperparameter optimization visualization.

        Reads `study:{study_id}:trials`, `study:{study_id}:progress`, and
        `wyolo:results:*:{study_id}:*` from Redis.

        Args:
            study_id: Unique study identifier.

        Returns:
            List[Dict[str, Any]]: Normalized trial metric entries.
        """
        trials: List[Dict[str, Any]] = []

        raw_trials = self.client.get(f"study:{study_id}:trials")
        if raw_trials:
            try:
                parsed = json.loads(raw_trials.decode("utf-8"))
                if isinstance(parsed, list):
                    for idx, item in enumerate(parsed, start=1):
                        if isinstance(item, dict):
                            trials.append(self._normalize_trial_entry(item, idx))
            except Exception:
                pass

        if not trials:
            raw_prog = self.client.get(f"study:{study_id}:progress")
            if raw_prog:
                try:
                    prog = json.loads(raw_prog.decode("utf-8"))
                    if isinstance(prog, dict):
                        if isinstance(prog.get("trials"), list):
                            for idx, item in enumerate(prog["trials"], start=1):
                                if isinstance(item, dict):
                                    trials.append(self._normalize_trial_entry(item, idx))
                        elif prog.get("metrics") or prog.get("best_fitness") is not None:
                            metrics = prog.get("metrics") if isinstance(prog.get("metrics"), dict) else {}
                            val = metrics.get("fitness") or metrics.get("map50") or prog.get("best_fitness") or 0.0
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
                except Exception:
                    pass

        if not trials:
            try:
                res_keys = sorted(self.client.keys(f"wyolo:results:*:{study_id}:*") or [])
                for idx, rk in enumerate(res_keys, start=1):
                    raw_res = self.client.get(rk)
                    if not raw_res:
                        continue
                    res_obj = json.loads(raw_res.decode("utf-8"))
                    if isinstance(res_obj, dict):
                        metrics = res_obj.get("metrics") if isinstance(res_obj.get("metrics"), dict) else {}
                        val = (
                            res_obj.get("value")
                            or res_obj.get("fitness")
                            or res_obj.get("best_fitness")
                            or metrics.get("fitness")
                            or metrics.get("map50")
                            or 0.0
                        )
                        trials.append(
                            self._normalize_trial_entry(
                                {
                                    "trial_number": res_obj.get("trial_number") or res_obj.get("trial") or idx,
                                    "value": val,
                                    "loss": res_obj.get("loss") or metrics.get("loss") or 0.0,
                                    "state": res_obj.get("state") or "COMPLETE",
                                    "params": res_obj.get("params") if isinstance(res_obj.get("params"), dict) else {},
                                },
                                idx,
                            )
                        )
            except Exception:
                pass

        return trials

    def cancel_study(self, study_id: str) -> bool:
        """Sends abort signal to cancel a running study and mark state in Redis.

        Never sends `terminate=True` to manager orchestrator nodes (`NAS_Train_service`
        or `neuralforge-manager`), targeting only invoker workers.

        Args:
            study_id: Unique study identifier.

        Returns:
            bool: True once cancellation signals have been written.
        """
        self.client.set(f"study:{study_id}:cancel", "1", ex=86400)
        self.client.set(f"wyolo:study:{study_id}:cancel", "1", ex=86400)
        self.client.set(f"study:{study_id}:cancelled", "1", ex=86400)
        self.client.delete(f"study:{study_id}:active_trial")
        self.client.srem("cluster:active_tasks", study_id)

        self.client.publish(
            "cluster:control:cancellations",
            json.dumps({"action": "cancel", "study_id": study_id, "timestamp": datetime.now().isoformat()}),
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
            if invoker_destinations:
                app.control.revoke(
                    study_id,
                    destination=invoker_destinations,
                    terminate=True,
                    signal="SIGTERM",
                )
            else:
                app.control.revoke(study_id, terminate=False)
        except Exception:
            pass

        return True
