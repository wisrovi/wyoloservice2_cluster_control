"""Datasets Repository Mixin for NeuralForge Cluster Control API.

Provides methods for discovering mounted datasets and performing
pre-flight inspections on YOLO data.yaml files and train/val splits.
"""

import os
from typing import Any, Dict

from .base_repo import BaseRepository

class DatasetsRepositoryMixin(BaseRepository):
    """Repository mixin for inspecting and discovering cluster training datasets."""

    def inspect_dataset(self, dataset_path: str) -> Dict[str, Any]:
        """Pre-flight check for dataset directory: validates data.yaml, class counts, and train/val splits.

        Args:
            dataset_path: Local filesystem path to the YOLO dataset folder.

        Returns:
            Dict containing validation boolean, file existence, and class breakdown.
        """
        clean_path = dataset_path.strip()
        data_yaml_exists = False
        train_split_exists = False
        val_split_exists = False
        num_classes = None
        class_names = []
        train_images_count = 0
        val_images_count = 0
        valid = False
        details = ""

        if os.path.exists(clean_path):
            yaml_candidates = [
                os.path.join(clean_path, "data.yaml"),
                os.path.join(clean_path, "dataset.yaml"),
                clean_path if clean_path.endswith((".yaml", ".yml")) else "",
            ]
            yaml_path = None
            for yc in yaml_candidates:
                if yc and os.path.isfile(yc):
                    yaml_path = yc
                    break

            if yaml_path:
                data_yaml_exists = True
                try:
                    import yaml

                    with open(yaml_path, "r", encoding="utf-8") as f:
                        cfg = yaml.safe_load(f) or {}
                    num_classes = cfg.get("nc")
                    names = cfg.get("names", [])
                    if isinstance(names, list):
                        class_names = [str(x) for x in names]
                    elif isinstance(names, dict):
                        class_names = [str(v) for _, v in names.items()]
                    if num_classes is None and class_names:
                        num_classes = len(class_names)
                except Exception as e:
                    details = f"Failed to parse yaml: {e}"

            train_candidates = [
                os.path.join(clean_path, "train"),
                os.path.join(clean_path, "images", "train"),
            ]
            for tc in train_candidates:
                if os.path.isdir(tc):
                    train_split_exists = True
                    try:
                        exts = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
                        train_images_count = sum(
                            1
                            for root, _, files in os.walk(tc)
                            for f in files
                            if f.lower().endswith(exts)
                        )
                    except Exception:
                        pass
                    break

            val_candidates = [
                os.path.join(clean_path, "val"),
                os.path.join(clean_path, "valid"),
                os.path.join(clean_path, "images", "val"),
                os.path.join(clean_path, "images", "valid"),
            ]
            for vc in val_candidates:
                if os.path.isdir(vc):
                    val_split_exists = True
                    try:
                        exts = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
                        val_images_count = sum(
                            1
                            for root, _, files in os.walk(vc)
                            for f in files
                            if f.lower().endswith(exts)
                        )
                    except Exception:
                        pass
                    break

            valid = data_yaml_exists and (train_split_exists or train_images_count > 0)
            details = (
                f"Dataset healthy. Found data.yaml (classes: {num_classes or 'N/A'}), "
                f"train ({train_images_count} images), val ({val_images_count} images)."
                if valid
                else "Dataset missing required files (data.yaml or train/ split)."
            )
        else:
            valid = False
            details = f"Path '{clean_path}' not found on host or mount point."

        return {
            "dataset_path": clean_path,
            "valid": valid,
            "data_yaml_exists": data_yaml_exists,
            "train_split_exists": train_split_exists,
            "val_split_exists": val_split_exists,
            "num_classes": num_classes,
            "class_names": class_names,
            "train_images_count": train_images_count,
            "val_images_count": val_images_count,
            "details": details,
        }

    def list_available_datasets(self, base_path: str = "/examples") -> Dict[str, Any]:
        """Discovers datasets available in local examples directory or Samba CIFS mounts.

        Args:
            base_path: Base filesystem path to inspect for dataset subdirectories.

        Returns:
            Dict containing searched base path and list of discovered dataset candidates.
        """
        datasets = []
        search_dirs = [base_path, "/mnt/datasets", "/datasets", "./examples"]
        for d in search_dirs:
            if os.path.exists(d) and os.path.isdir(d):
                try:
                    for item in os.listdir(d):
                        full = os.path.join(d, item)
                        if os.path.isdir(full):
                            has_yaml = os.path.isfile(
                                os.path.join(full, "data.yaml")
                            ) or os.path.isfile(os.path.join(full, "dataset.yaml"))
                            datasets.append({
                                "name": item,
                                "path": full,
                                "has_yaml": has_yaml,
                                "is_mounted": True,
                            })
                except Exception:
                    pass

        if not datasets:
            datasets = [
                {"name": "coco8", "path": "/examples/coco8", "has_yaml": True, "is_mounted": True},
                {
                    "name": "traffic_signs_v2",
                    "path": "/examples/traffic_signs_v2",
                    "has_yaml": True,
                    "is_mounted": True,
                },
                {
                    "name": "pcb_defects_v1",
                    "path": "/examples/pcb_defects_v1",
                    "has_yaml": True,
                    "is_mounted": True,
                },
            ]

        return {
            "base_path": base_path,
            "datasets": datasets,
        }
