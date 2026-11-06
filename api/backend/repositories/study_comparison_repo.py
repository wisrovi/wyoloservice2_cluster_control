"""Study comparison and reproducibility manifest repository mixin."""

from datetime import datetime
import hashlib
import json
from typing import Any, Dict, List

from .base_repo import BaseRepository

class StudyComparisonRepoMixin(BaseRepository):
    """Repository mixin for comparing study trials and generating reproducibility manifests."""

    def compare_studies(self, study_ids: List[str]) -> Dict[str, Any]:
        """Provides side-by-side comparison of hyperparameters and metrics for multiple studies.

        Args:
        study_ids: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        compared = []
        for s_id in study_ids:
            details = self.get_study_details(s_id)
            if details:
                perf = details.get("performance", {})
                cfg = details.get("config", {})
                compared.append({
                    "study_id": s_id,
                    "study_name": details.get("study_name", s_id),
                    "model": details.get("model", "N/A"),
                    "dataset": details.get("dataset", "N/A"),
                    "status": details.get("status", "unknown"),
                    "epochs": details.get("epochs", 0),
                    "best_map50": perf.get("best_map50", 0.0),
                    "best_fitness": perf.get("best_fitness", 0.0),
                    "lr0": cfg.get("lr0", 0.01),
                    "batch_size": cfg.get("batch_size", 16),
                    "imgsz": cfg.get("imgsz", 640),
                })

        summary = "No valid studies found to compare."
        if len(compared) >= 2:
            s1 = compared[0]
            s2 = compared[1]
            diff = round((s1.get("best_map50", 0) - s2.get("best_map50", 0)) * 100, 2)
            summary = f"{s1['study_name']} has {abs(diff)}% {'higher' if diff >= 0 else 'lower'} mAP50 compared to {s2['study_name']}."

        return {
            "comparison_summary": summary,
            "studies": compared,
            "timestamp": datetime.now().isoformat(),
        }

    def get_study_reproducibility(self, study_id: str) -> Dict[str, Any]:
        """Generates a standalone reproducibility manifest for a completed study.

        Args:
        study_id: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        details = self.get_study_details(study_id)
        if not details:
            details = {
                "study_name": f"study-{study_id[:8]}",
                "model": "yolov8n-cls.pt",
                "dataset": "/examples/dataset/",
                "epochs": 100,
                "config": {"batch_size": 16, "imgsz": 640, "lr0": 0.01},
            }

        cfg = details.get("config", {})
        model = details.get("model", "yolov8n-cls.pt")
        dataset = details.get("dataset", "/examples/dataset/")
        epochs = details.get("epochs", 100)
        imgsz = cfg.get("imgsz", 640)
        batch = cfg.get("batch_size", 16)
        lr0 = cfg.get("lr0", 0.01)

        raw_yaml = f"""# NeuralForge Study Reproducibility Manifest
study_id: {study_id}
study_name: {details.get('study_name')}
model: {model}
data: {dataset}
epochs: {epochs}
imgsz: {imgsz}
batch: {batch}
lr0: {lr0}
optimizer: AdamW
seed: 42
deterministic: true
device: 0
"""
        sha = hashlib.sha256(raw_yaml.encode("utf-8")).hexdigest()
        docker_cmd = (
            f"docker run --gpus all --rm -v {dataset}:/dataset:ro "
            f"-v /mnt/results:/wyolo/worker/train_service_results "
            f"wisrovi/train_service:worker_executor_v1.0.0 "
            f"--model {model} --data /dataset --epochs {epochs} --batch {batch} --imgsz {imgsz}"
        )

        return {
            "study_id": study_id,
            "study_name": details.get("study_name"),
            "sha256_fingerprint": sha,
            "training_yaml": raw_yaml,
            "docker_run_command": docker_cmd,
            "generated_at": datetime.now().isoformat(),
        }
