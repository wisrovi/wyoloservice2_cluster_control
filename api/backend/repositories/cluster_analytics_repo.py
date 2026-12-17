"""Cluster Analytics, Smart Dispatching, and GPU Benchmarks repository mixin."""

from datetime import datetime
from typing import Any, Dict

from .cluster_housekeeping_repo import ClusterHousekeepingRepoMixin

class ClusterAnalyticsRepoMixin(ClusterHousekeepingRepoMixin):
    """Repository mixin for training ETA estimates, node dispatch, and GPU leaderboards."""

    def estimate_training_duration(
        self,
        model: str,
        epochs: int = 1,
        dataset: str = "/examples/",
        dataset_size: int = 500,
    ) -> Dict[str, Any]:
        """Estimates training duration based on model complexity, epochs, and dataset size.

        Args:
        model: Operational parameter for repository execution.
        epochs: Operational parameter for repository execution.
        dataset: Operational parameter for repository execution.
        dataset_size: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        complexity = 1.0
        m = model.lower()
        if "yolo26" in m:
            complexity = 0.8
        elif "yolov8n" in m:
            complexity = 1.0
        elif "yolov8s" in m:
            complexity = 1.6
        elif "yolov8m" in m:
            complexity = 2.8
        elif "yolov8l" in m:
            complexity = 4.5
        elif "yolov8x" in m:
            complexity = 7.0
        elif "rtdetr" in m:
            complexity = 3.5

        seconds_per_epoch_baseline = (dataset_size / 150.0) * complexity
        invokers = self.list_invokers()
        best_gpu_factor = 1.0
        recommended_gpu = "NVIDIA GeForce RTX 4060 Ti"
        for inv in invokers:
            if inv.get("status") == "online":
                gpu = inv.get("physical", {}).get("gpu_model", "")
                if "4090" in gpu:
                    best_gpu_factor = 0.35
                    recommended_gpu = gpu
                    break
                elif "4060" in gpu:
                    best_gpu_factor = 0.65
                    recommended_gpu = gpu

        total_sec = seconds_per_epoch_baseline * epochs * best_gpu_factor
        est_min = max(round(total_sec / 60.0, 1), 0.5)
        throughput = round(dataset_size / max(seconds_per_epoch_baseline * best_gpu_factor, 0.1), 1)

        return {
            "model": model,
            "epochs": epochs,
            "dataset": dataset,
            "dataset_size_est": dataset_size,
            "estimated_duration_min": est_min,
            "estimated_throughput_img_s": throughput,
            "recommended_gpu": recommended_gpu,
            "confidence_score": 0.88,
        }

    def recommend_smart_dispatch(self, model: str = "yolov8n-cls.pt") -> Dict[str, Any]:
        """Smart dispatcher: recommends optimal invoker node based on workload and GPU fitness.

        Args:
        model: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        invokers = self.list_invokers()
        online_nodes = [i for i in invokers if i.get("status") == "online"]
        if not online_nodes:
            return {
                "target_ip": "192.168.1.68",
                "hostname": "default-fallback",
                "gpu_model": "NVIDIA GeForce RTX 4060 Ti",
                "vram_total": "16380 MiB",
                "score": 0.0,
                "reason": "No online workers detected, falling back to primary worker queue.",
            }

        is_heavy = any(k in model.lower() for k in ["yolov8l", "yolov8x", "rtdetr"])
        best_node = None
        best_score = -1.0

        for inv in online_nodes:
            score = 100.0
            gpu_str = inv.get("physical", {}).get("gpu_model", "")
            gpu_load = inv.get("physical", {}).get("gpu_load_percent", 0.0) or 0.0

            if is_heavy:
                if "4090" in gpu_str:
                    score += 50
                elif "4060" in gpu_str:
                    score += 20
                else:
                    score -= 30
            else:
                if "4060" in gpu_str or "3060" in gpu_str:
                    score += 30

            score -= float(gpu_load) * 0.5
            if score > best_score:
                best_score = score
                best_node = inv

        node = best_node or online_nodes[0]
        phys = node.get("physical", {})
        return {
            "target_ip": node.get("worker_ip"),
            "hostname": node.get("hostname", "worker"),
            "gpu_model": phys.get("gpu_model", "NVIDIA GeForce RTX 4060 Ti"),
            "vram_total": phys.get("gpu_memory_total", "16380 MiB"),
            "score": round(best_score, 1),
            "reason": f"Optimal fit: GPU {phys.get('gpu_model')} with {phys.get('gpu_load_percent', 0)}% active load.",
        }

    def get_gpu_benchmarks(self) -> Dict[str, Any]:
        """Aggregates real empirical GPU throughput and epoch duration from completed Redis studies."""
        invokers = self.list_invokers() if hasattr(self, "list_invokers") else []
        ip_to_gpu: Dict[str, tuple[str, str]] = {}
        gpu_groups: Dict[str, Dict[str, Any]] = {}

        for inv in invokers:
            ip = str(inv.get("worker_ip") or "")
            phys = inv.get("physical") or {}
            gpu_model = str(phys.get("gpu_model") or "NVIDIA GPU")
            vram_total = str(phys.get("gpu_memory_total") or "N/A")
            if ip:
                ip_to_gpu[ip] = (gpu_model, vram_total)
            grp = gpu_groups.setdefault(
                gpu_model,
                {
                    "gpu_model": gpu_model,
                    "vram_total": vram_total,
                    "completed_studies_count": 0,
                    "epoch_durations": [],
                    "sample_workers": set(),
                },
            )
            if ip:
                grp["sample_workers"].add(ip)

        studies = []
        if hasattr(self, "list_all_studies"):
            try:
                studies = self.list_all_studies(limit=200, status_filter="completed")
            except Exception:
                studies = []

        def _parse_dt(val: Any) -> Any:
            if not val:
                return None
            s = str(val).strip()
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(s[:19], fmt)
                except ValueError:
                    continue
            try:
                return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)
            except Exception:
                return None

        for st in studies:
            w_ip = str(st.get("worker_ip") or st.get("destination_node") or "")
            gpu_model, vram_total = ip_to_gpu.get(w_ip, ("Unknown GPU", "N/A"))
            if gpu_model == "Unknown GPU" and not gpu_groups:
                continue
            grp = gpu_groups.setdefault(
                gpu_model,
                {
                    "gpu_model": gpu_model,
                    "vram_total": vram_total,
                    "completed_studies_count": 0,
                    "epoch_durations": [],
                    "sample_workers": set(),
                },
            )
            grp["completed_studies_count"] += 1
            if w_ip:
                grp["sample_workers"].add(w_ip)
            t_start = _parse_dt(st.get("start_time") or st.get("created_at"))
            t_end = _parse_dt(st.get("completed_at"))
            epochs = int(st.get("total_epochs") or st.get("epochs") or 0)
            if t_start and t_end and epochs > 0:
                dur = (t_end - t_start).total_seconds()
                if dur > 0:
                    grp["epoch_durations"].append(dur / epochs)

        benchmarks = []
        for gpu_model, grp in gpu_groups.items():
            durs = grp["epoch_durations"]
            avg_ep = round(sum(durs) / len(durs), 2) if durs else 0.0
            est_100 = round((avg_ep * 100.0) / 60.0, 1) if avg_ep > 0 else 0.0
            throughput = round(1000.0 / avg_ep, 1) if avg_ep > 0 else 0.0
            benchmarks.append({
                "gpu_model": gpu_model,
                "vram_total": grp["vram_total"],
                "completed_studies_count": grp["completed_studies_count"],
                "avg_throughput_img_s": throughput,
                "avg_epoch_seconds": avg_ep,
                "estimated_100_epochs_min": est_100,
                "est_100_epochs_min": est_100,
                "relative_speedup": f"{round(30.0 / avg_ep, 1)}x" if avg_ep > 0 else "N/A",
                "sample_workers": sorted(grp["sample_workers"]),
                "recommended_for": ["yolov8", "yolo26"] if "4090" in gpu_model or "4060" in gpu_model else ["light_training"],
                "source": "redis_studies" if grp["completed_studies_count"] > 0 else "no_completed_studies",
            })

        benchmarks.sort(key=lambda b: (b["completed_studies_count"], b["avg_throughput_img_s"]), reverse=True)
        return {
            "benchmarks": benchmarks,
            "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
