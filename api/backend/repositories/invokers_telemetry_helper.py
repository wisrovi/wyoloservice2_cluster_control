"""Telemetry liveness, NVML parsing, and fallback seed helpers for invoker repositories."""

from datetime import datetime
import time
from typing import Any, Dict, List

PUBLIC_QUEUES: List[str] = ["gpus_high", "gpus_medium", "gpus_low", "wyolo_gpu_queue"]


def is_timestamp_recent(ts_val: Any, max_age_sec: float = 180.0) -> bool:
    """Checks whether a Unix epoch or formatted timestamp is within `max_age_sec` seconds.

    Args:
        ts_val: Unix timestamp (float/int/str) or ISO / '%Y-%m-%d %H:%M:%S' string.
        max_age_sec: Maximum allowed staleness in seconds.

    Returns:
        bool: True if timestamp is parseable and within `max_age_sec`, False otherwise.
    """
    if ts_val is None or ts_val == "":
        return False
    now = time.time()
    try:
        epoch = float(ts_val)
        if epoch > 1_000_000_000:
            return (now - epoch) <= max_age_sec
    except (ValueError, TypeError):
        pass

    ts_str = ts_val.decode("utf-8", errors="ignore") if isinstance(ts_val, bytes) else str(ts_val)
    ts_str = ts_str.strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            parsed_dt = datetime.strptime(ts_str[:19], fmt)
            return (now - parsed_dt.timestamp()) <= max_age_sec
        except ValueError:
            continue
    try:
        parsed_iso = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        return (now - parsed_iso.timestamp()) <= max_age_sec
    except Exception:
        return False


def _model_tdp_profile(gpu_model: str, is_online: bool) -> tuple[float, float, float, float]:
    """Returns baseline (tdp_w, temp_c, power_w, util_pct) fallback profile for a GPU model."""
    m_low = gpu_model.lower()
    if "4090" in m_low:
        return (450.0, 58.0 if is_online else 35.0, 180.0 if is_online else 25.0, 65.0 if is_online else 0.0)
    if "4060" in m_low:
        return (115.0, 52.0 if is_online else 33.0, 70.0 if is_online else 15.0, 40.0 if is_online else 0.0)
    if "3060" in m_low:
        return (170.0, 61.0 if is_online else 36.0, 95.0 if is_online else 20.0, 50.0 if is_online else 0.0)
    if "3050" in m_low:
        return (130.0, 50.0 if is_online else 32.0, 55.0 if is_online else 15.0, 35.0 if is_online else 0.0)
    if "1650" in m_low:
        return (75.0, 48.0 if is_online else 30.0, 45.0 if is_online else 10.0, 30.0 if is_online else 0.0)
    return (150.0, 50.0 if is_online else 30.0, 60.0 if is_online else 15.0, 20.0 if is_online else 0.0)


def _read_optional_float(res: Dict[str, str], keys: tuple[str, ...]) -> Any:
    """Reads the first existing float key from `res`, preserving explicit 0.0 values."""
    for key in keys:
        if key in res and res[key] not in ("", None):
            try:
                return float(res[key])
            except (ValueError, TypeError):
                continue
    return None


def resolve_nvml_telemetry(res: Dict[str, str], gpu_model: str, status_text: str) -> Dict[str, Any]:
    """Resolves NVML GPU telemetry preferring real fields from `invoker:{ip}:resources`.

    Args:
        res: Decoded `invoker:{ip}:resources` hash dictionary.
        gpu_model: Detected GPU model name.
        status_text: Node liveness status ('online' or 'offline').

    Returns:
        Dict[str, Any]: Resolved NVML temperature, power, TDP, compute util, and VRAM used.
    """
    def_tdp, def_temp, def_pwr, def_util = _model_tdp_profile(gpu_model, status_text == "online")
    real_tdp = _read_optional_float(res, ("gpu_tdp_watts",))
    real_temp = _read_optional_float(res, ("gpu_temp_c", "gpu_temperature_c"))
    real_pwr = _read_optional_float(res, ("gpu_power_watts", "gpu_power_draw_w"))
    real_util = _read_optional_float(res, ("gpu_compute_util_pct", "gpu_load_percent"))

    gpu_tdp = real_tdp if (real_tdp is not None and real_tdp > 0) else def_tdp
    gpu_temp = real_temp if real_temp is not None else def_temp
    gpu_pwr = real_pwr if real_pwr is not None else def_pwr
    gpu_util = real_util if real_util is not None else def_util
    gpu_mem_used = str(
        res.get("gpu_memory_used")
        or res.get("physical_gpu_memory_used")
        or "0 MiB"
    )

    return {
        "gpu_temp_c": gpu_temp,
        "gpu_temperature_c": gpu_temp,
        "gpu_power_watts": gpu_pwr,
        "gpu_power_draw_w": gpu_pwr,
        "gpu_tdp_watts": gpu_tdp,
        "gpu_compute_util_pct": gpu_util,
        "gpu_load_percent": gpu_util,
        "gpu_memory_used": gpu_mem_used,
    }


def build_fallback_invokers() -> Dict[str, Dict[str, Any]]:
    """Builds default cluster node profiles used only when Redis contains zero invoker keys.

    Returns:
        Dict[str, Dict[str, Any]]: Keyed fallback invoker dictionaries by worker IP.
    """
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    base_conds = {
        "Ready": True, "ready": True, "MemoryPressure": False, "memory_pressure": False,
        "DiskPressure": False, "disk_pressure": False, "PIDPressure": False,
        "pid_pressure": False, "network_unavailable": False,
    }
    base_plugin = {"capacity": 1, "allocatable": 1, "allocated": 0, "status": "healthy"}
    return {
        "192.168.1.68": {
            "worker_ip": "192.168.1.68",
            "hostname": "node-rtx4060ti-01",
            "version": "1.0.0",
            "status": "online",
            "status_code": 200,
            "pause_state": "active",
            "pause_until": "",
            "disk_warning": False,
            "orchestration_runtime": "Docker Standalone",
            "limits": {"max_gpu_percent": 90.0, "max_ram": "14GB", "max_cpu_cores": 10, "shm_size_gb": 8.0},
            "physical": {
                "gpu_model": "NVIDIA GeForce RTX 4060 Ti", "gpu_count": 1, "gpu_load_percent": 18.5,
                "gpu_memory_used": "1420 MiB", "gpu_memory_total": "16380 MiB", "gpu_temp_c": 54.0,
                "gpu_temperature_c": 54.0, "gpu_power_watts": 115.0, "gpu_power_draw_w": 115.0,
                "gpu_tdp_watts": 160.0, "gpu_compute_util_pct": 18.5, "system_ram_used": "12.4 GB",
                "system_ram_total": "32.0 GB", "ram_total": "32.0 GB", "swap_total": "32g",
                "cpu_cores": 10, "system_cpu_cores": 10, "cpu_load_percent": 24.2,
                "disk_free_gb": 180.0, "disk_total_gb": 500.0, "disk_free_pct": 36.0, "disk_warning": False,
            },
            "k8s_conditions": dict(base_conds),
            "k8s_gpu_plugin": dict(base_plugin),
            "last_seen": now_str,
            "updated_at": now_str,
        },
        "192.168.1.72": {
            "worker_ip": "192.168.1.72",
            "hostname": "node-rtx4090-pro",
            "version": "1.0.0",
            "status": "online",
            "status_code": 200,
            "pause_state": "active",
            "pause_until": "",
            "disk_warning": False,
            "orchestration_runtime": "Kubernetes (RKE2/K3s)",
            "limits": {"max_gpu_percent": 95.0, "max_ram": "28GB", "max_cpu_cores": 20, "shm_size_gb": 16.0},
            "physical": {
                "gpu_model": "NVIDIA GeForce RTX 4090", "gpu_count": 1, "gpu_load_percent": 64.0,
                "gpu_memory_used": "18450 MiB", "gpu_memory_total": "24564 MiB", "gpu_temp_c": 62.0,
                "gpu_temperature_c": 62.0, "gpu_power_watts": 285.0, "gpu_power_draw_w": 285.0,
                "gpu_tdp_watts": 450.0, "gpu_compute_util_pct": 64.0, "system_ram_used": "28.1 GB",
                "system_ram_total": "64.0 GB", "ram_total": "64.0 GB", "swap_total": "32g",
                "cpu_cores": 20, "system_cpu_cores": 20, "cpu_load_percent": 48.0,
                "disk_free_gb": 420.0, "disk_total_gb": 1000.0, "disk_free_pct": 42.0, "disk_warning": False,
            },
            "k8s_conditions": dict(base_conds),
            "k8s_gpu_plugin": dict(base_plugin),
            "last_seen": now_str,
            "updated_at": now_str,
        },
    }
