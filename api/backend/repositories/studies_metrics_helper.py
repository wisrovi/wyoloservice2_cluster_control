"""Pure parsing and metric extraction helpers for study repositories."""

import json
from typing import Any, Dict, List, Optional

OBJECTIVE_METRIC_KEYS = (
    "best_fitness",
    "fitness",
    "value",
    "accuracy",
    "metrics/accuracy_top1",
    "map50",
    "mAP50",
    "metrics/mAP50(B)",
    "metrics/mAP50(M)",
    "metrics/mAP50(P)",
    "best_map50",
)

MAP50_METRIC_KEYS = (
    "map50",
    "mAP50",
    "metrics/mAP50(B)",
    "metrics/mAP50(M)",
    "metrics/mAP50(P)",
    "best_map50",
)


def safe_json_loads(raw: Any) -> Dict[str, Any]:
    """Safely parses raw Redis bytes or string into a dictionary.

    Args:
        raw: Raw bytes, JSON string, or Python object read from Redis.

    Returns:
        Dict[str, Any]: Parsed dictionary, or wrapped value/message dict.
    """
    if not raw:
        return {}
    if isinstance(raw, dict):
        return dict(raw)
    try:
        text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except Exception:
        text = raw.decode("utf-8", errors="ignore") if isinstance(raw, bytes) else str(raw)
        return {"message": text}


def extract_first_float(sources: List[Dict[str, Any]], keys: tuple[str, ...]) -> Optional[float]:
    """Extracts the first convertible float value matching any candidate key across dicts.

    Args:
        sources: Ordered list of candidate dictionaries to inspect.
        keys: Ordered tuple of metric key names to check.

    Returns:
        Optional[float]: First valid float found, or None.
    """
    for src in sources:
        if not isinstance(src, dict):
            continue
        for key in keys:
            val = src.get(key)
            if val is not None:
                try:
                    return float(val)
                except (ValueError, TypeError):
                    continue
    return None


def parse_eta_info(
    prog_data: Dict[str, Any],
    trial_data: Dict[str, Any],
    total_epochs: int,
    current_epoch: int,
    status: str,
) -> tuple[int, Any]:
    """Resolves ETA seconds and raw ETA value from progress/trial payloads.

    Args:
        prog_data: Parsed `study:{id}:progress` dictionary.
        trial_data: Parsed `study:{id}:active_trial` dictionary.
        total_epochs: Configured total epochs.
        current_epoch: Current epoch counter.
        status: Computed study status string.

    Returns:
        tuple[int, Any]: Tuple of (eta_seconds, raw_or_formatted_eta).
    """
    raw_eta = prog_data.get("eta")
    if raw_eta is None:
        raw_eta = prog_data.get("eta_seconds")
    if raw_eta is None:
        raw_eta = trial_data.get("eta")

    if raw_eta is not None:
        if isinstance(raw_eta, (int, float)):
            return max(int(raw_eta), 0), raw_eta
        eta_str = str(raw_eta).strip()
        if eta_str:
            cleaned = eta_str.lower().rstrip("s").strip()
            try:
                return max(int(float(cleaned)), 0), eta_str
            except ValueError:
                parts = eta_str.split(":")
                try:
                    if len(parts) == 3:
                        secs = int(parts[0]) * 3600 + int(parts[1]) * 60 + int(float(parts[2]))
                        return max(secs, 0), eta_str
                    if len(parts) == 2:
                        secs = int(parts[0]) * 60 + int(float(parts[1]))
                        return max(secs, 0), eta_str
                except ValueError:
                    return 0, eta_str

    est_secs = int(max((total_epochs - current_epoch) * 3.2, 0)) if status == "running" else 0
    return est_secs, est_secs if status == "running" else None


def find_wyolo_keys(
    client: Any,
    prefix: str,
    study_id: str,
    study_name: Optional[str] = None,
) -> List[str]:
    """Finds matching `wyolo:{prefix}:*` keys by study_id and optional study_name.

    Args:
        client: Active Redis client.
        prefix: Key namespace prefix (e.g. 'wyolo:results', 'wyolo:errors', 'wyolo:request').
        study_id: Study identifier.
        study_name: Optional human-readable study name used by worker keys.

    Returns:
        List[str]: Sorted deduplicated Redis key strings.
    """
    patterns = [f"{prefix}:*:{study_id}:*", f"{prefix}:*:{study_id}"]
    if study_name and study_name != study_id:
        patterns.extend([f"{prefix}:*:{study_name}:*", f"{prefix}:*:{study_name}"])

    matched = set()
    for pat in patterns:
        try:
            for raw_k in client.keys(pat) or []:
                k_str = raw_k.decode("utf-8") if isinstance(raw_k, bytes) else str(raw_k)
                matched.add(k_str)
        except Exception:
            continue
    return sorted(matched)


def extract_study_id_from_wyolo_key(key_str: str) -> Optional[str]:
    """Extracts the study identifier segment from a `wyolo:{kind}:...` Redis key.

    Args:
        key_str: Full Redis key string (e.g. 'wyolo:errors:26-06-23:study-1:12-03').

    Returns:
        Optional[str]: Extracted study identifier, or None if malformed.
    """
    parts = key_str.split(":")
    if len(parts) >= 4 and parts[3]:
        return parts[3]
    if len(parts) == 3 and parts[2]:
        return parts[2]
    return None
