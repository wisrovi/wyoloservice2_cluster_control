"""Task diagnostics and live streaming logs repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List

from .studies_metrics_helper import find_wyolo_keys, safe_json_loads
from .study_comparison_repo import StudyComparisonRepoMixin


class TaskDiagnosticsRepoMixin(StudyComparisonRepoMixin):
    """Repository mixin for reading study training logs and diagnostic root causes."""

    @staticmethod
    def _format_log_entry(raw_item: Any) -> str:
        """Formats a raw Redis log item into a clean human-readable string.

        Args:
            raw_item: Raw bytes or string log entry from Redis list.

        Returns:
            str: Formatted log line string.
        """
        text = raw_item.decode("utf-8", errors="ignore") if isinstance(raw_item, bytes) else str(raw_item)
        stripped = text.strip()
        if stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
                if isinstance(parsed, dict):
                    if "line" in parsed and len(parsed) == 1:
                        return str(parsed["line"])
                    ts = parsed.get("timestamp") or parsed.get("time") or ""
                    lvl = parsed.get("level") or "INFO"
                    msg = parsed.get("message") or parsed.get("msg") or parsed.get("line") or json.dumps(parsed)
                    return f"[{ts}] [{lvl}] {msg}" if ts else f"[{lvl}] {msg}"
            except Exception:
                pass
        return stripped

    def get_task_logs(self, study_id: str, limit: int = 200) -> List[str]:
        """Retrieves formatted stdout/stderr lines from a training run as plain strings.

        Supports Redis ``list``, ``string`` (JSON array or newline-delimited text),
        and ``hash`` representations of ``study:{study_id}:logs`` safely.

        Args:
            study_id: Unique study identifier.
            limit: Maximum number of log lines to retrieve.

        Returns:
            List[str]: Formatted log lines (never raw dicts).
        """
        logs: List[str] = []
        log_key = f"study:{study_id}:logs"
        raw_type = self.client.type(log_key) if hasattr(self.client, "type") else "list"
        key_type = raw_type.decode("utf-8", errors="ignore") if isinstance(raw_type, bytes) else str(raw_type or "")

        if key_type == "list":
            raw_logs = self.client.lrange(log_key, 0, limit - 1)
            for line in raw_logs or []:
                logs.append(self._format_log_entry(line))
        elif key_type == "string":
            raw_val = self.client.get(log_key)
            if raw_val:
                text = raw_val.decode("utf-8", errors="ignore") if isinstance(raw_val, bytes) else str(raw_val)
                parsed = safe_json_loads(text)
                if isinstance(parsed, list):
                    for item in parsed[-limit:]:
                        logs.append(self._format_log_entry(item if not isinstance(item, dict) else json.dumps(item)))
                elif isinstance(parsed, dict):
                    logs.append(self._format_log_entry(json.dumps(parsed)))
                else:
                    for line in text.splitlines()[-limit:]:
                        if line.strip():
                            logs.append(self._format_log_entry(line))
        elif key_type == "hash":
            raw_hash = self.client.hgetall(log_key) or {}
            for _, val in sorted(raw_hash.items(), key=lambda kv: str(kv[0]))[-limit:]:
                logs.append(self._format_log_entry(val))

        if not logs:
            details = self.get_study_details(study_id)
            status = details.get("status", "queued") if details else "unknown"
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            logs = [
                f"[{now_str}] [INFO] Study {study_id} registered (status: {status}).",
                f"[{now_str}] [INFO] Waiting for or streaming executor container telemetry.",
            ]
        return logs

    def get_task_diagnostics(self, study_id: str) -> Dict[str, Any]:
        """Provides root cause analysis, error trace, and suggested remedies for a study.

        Checks both `study:{study_id}:error` and `wyolo:errors:*` (Hash or String)
        via `read_wyolo_key`.

        Args:
            study_id: Unique study identifier.

        Returns:
            Dict[str, Any]: Root cause diagnostic dictionary.
        """
        details = self.get_study_details(study_id)
        study_name = details.get("study_name") if details else None

        raw_err = self.client.get(f"study:{study_id}:error")
        if not raw_err:
            err_keys = find_wyolo_keys(self.client, "wyolo:errors", study_id, study_name)
            if err_keys:
                raw_err = self.read_wyolo_key(err_keys[-1], "error")

        err_msg = ""
        err_ts = None
        if raw_err:
            err_data = safe_json_loads(raw_err)
            err_msg = str(
                err_data.get("message")
                or err_data.get("error")
                or err_data.get("detail")
                or err_data.get("traceback")
                or (raw_err.decode("utf-8", errors="ignore") if isinstance(raw_err, bytes) else str(raw_err))
            )
            err_ts = err_data.get("timestamp")

        status = details.get("status") if details else ("failed" if err_msg else "unknown")
        root_cause = "None detected (Study completed, queued, or running nominally)"
        suggested_action = "No corrective action necessary."
        severity = "info"

        err_low = err_msg.lower()
        if "cuda" in err_low or "out of memory" in err_low or "oom" in err_low:
            root_cause = "CUDA Out of Memory (OOM) error occurred during batch forward pass."
            suggested_action = "Reduce 'batch_size' in training configuration or dispatch to an RTX 4090 node."
            severity = "critical"
        elif "samba" in err_low or "dataset" in err_low or "no such file" in err_low:
            root_cause = "Dataset I/O Error: Unable to access images directory on CIFS/Samba mount."
            suggested_action = "Verify Samba share mount point at /mnt/datasets on target worker."
            severity = "warning"
        elif "nan" in err_low:
            root_cause = "Gradient explosion: Loss reached NaN during training."
            suggested_action = "Lower initial learning rate (lr0) or enable AMP (automatic mixed precision)."
            severity = "warning"
        elif status == "failed" or err_msg:
            root_cause = f"Process terminated abnormally: {err_msg or 'Non-zero exit code'}"
            suggested_action = "Inspect worker system logs and Docker daemon health."
            severity = "critical"

        return {
            "study_id": study_id,
            "status": status,
            "error": err_msg or "None",
            "error_message": err_msg or None,
            "root_cause": root_cause,
            "severity": severity,
            "suggested_action": suggested_action,
            "suggested_fix": suggested_action,
            "timestamp": err_ts or datetime.now().isoformat(),
            "analyzed_at": err_ts or datetime.now().isoformat(),
        }
