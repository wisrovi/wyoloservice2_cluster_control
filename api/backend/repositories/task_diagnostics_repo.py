"""Task diagnostics and live streaming logs repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict, List

from .study_comparison_repo import StudyComparisonRepoMixin


class TaskDiagnosticsRepoMixin(StudyComparisonRepoMixin):
    """Repository mixin for reading study training logs and diagnostic root causes."""

    @staticmethod
    def _format_log_entry(raw_item: Any) -> str:
        """Formats a raw Redis log item into a clean human-readable string."""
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
                    if ts:
                        return f"[{ts}] [{lvl}] {msg}"
                    return f"[{lvl}] {msg}"
            except Exception:
                pass
        return stripped

    def get_task_logs(self, study_id: str, limit: int = 200) -> List[str]:
        """Retrieves formatted stdout/stderr lines from a training run as plain strings.

        Args:
            study_id: Unique study identifier.
            limit: Maximum number of log lines to retrieve.

        Returns:
            List[str]: Formatted log lines (never raw dicts).
        """
        logs: List[str] = []
        raw_logs = self.client.lrange(f"study:{study_id}:logs", 0, limit - 1)
        if raw_logs:
            for line in raw_logs:
                logs.append(self._format_log_entry(line))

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

        Matches `TaskDiagnosticsResponse` DTO keys (`study_id`, `status`, `error`,
        `root_cause`, `suggested_action`, `timestamp`) and checks both
        `study:{study_id}:error` and `wyolo:errors:*:{study_id}:*`.

        Args:
            study_id: Unique study identifier.

        Returns:
            Dict[str, Any]: Root cause diagnostic dictionary.
        """
        raw_err = self.client.get(f"study:{study_id}:error")
        if not raw_err:
            try:
                wyolo_err_keys = self.client.keys(f"wyolo:errors:*:{study_id}:*") or []
                if wyolo_err_keys:
                    raw_err = self.client.get(wyolo_err_keys[-1])
            except Exception:
                raw_err = None

        err_msg = ""
        err_ts = None
        if raw_err:
            text = raw_err.decode("utf-8", errors="ignore") if isinstance(raw_err, bytes) else str(raw_err)
            try:
                err_data = json.loads(text)
                if isinstance(err_data, dict):
                    err_msg = str(
                        err_data.get("message")
                        or err_data.get("error")
                        or err_data.get("traceback")
                        or text
                    )
                    err_ts = err_data.get("timestamp")
                else:
                    err_msg = text
            except Exception:
                err_msg = text

        details = self.get_study_details(study_id)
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
