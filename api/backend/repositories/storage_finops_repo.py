"""Cluster Storage inspection repository mixin."""

from datetime import datetime
import json
import os
import shutil
import socket
import time
from typing import Any, Dict
import urllib.request

from backend.config import settings
from .cluster_finops_repo import ClusterFinopsRepoMixin

class StorageFinopsRepoMixin(ClusterFinopsRepoMixin):
    """Repository mixin for Samba CIFS and MinIO S3 storage health and inspection."""

    def get_cluster_storage(self) -> Dict[str, Any]:
        """Inspects Samba CIFS and MinIO S3 storage health and capacity."""
        cifs_used_gb = 0.0
        cifs_total_gb = 0.0
        cifs_perms = "TCP probe only (no local mount)"
        t0 = time.time()
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.0)
            cifs_mount_online = sock.connect_ex((settings.CONTROL_HOST, 23449)) == 0
            sock.close()
        except Exception:
            cifs_mount_online = False
        cifs_latency_ms = round((time.time() - t0) * 1000, 2)

        for mount_cand in ("/home/yolo/shared", "/wyolo/control_server/datasets", "/mnt/datasets", "/datasets"):
            if os.path.isdir(mount_cand):
                try:
                    du = shutil.disk_usage(mount_cand)
                    cifs_total_gb = round(du.total / (1024 ** 3), 1)
                    cifs_used_gb = round(du.used / (1024 ** 3), 1)
                    cifs_perms = "read/write (mounted)"
                    break
                except Exception:
                    pass

        raw_cache = self.client.get("cluster:storage:cifs_cache")
        if raw_cache and cifs_total_gb == 0.0:
            try:
                cifs_meta = json.loads(raw_cache.decode("utf-8"))
                cifs_used_gb = float(cifs_meta.get("used_gb", 0.0))
                cifs_total_gb = float(cifs_meta.get("total_gb", 0.0))
                cifs_perms = "read/write (redis cache)"
            except Exception:
                pass

        minio_used_gb = 0.0
        minio_total_gb = 0.0
        minio_objects = 0
        minio_endpoint = f"http://{settings.CONTROL_HOST}:23439"
        t1 = time.time()
        try:
            req = urllib.request.Request(f"{minio_endpoint}/minio/health/live", method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                minio_online = int(resp.status) == 200
        except Exception:
            minio_online = False
        minio_latency_ms = round((time.time() - t1) * 1000, 2)

        raw_minio_cache = self.client.get("cluster:storage:minio_cache")
        if raw_minio_cache:
            try:
                m_meta = json.loads(raw_minio_cache.decode("utf-8"))
                minio_used_gb = float(m_meta.get("used_gb", 0.0))
                minio_total_gb = float(m_meta.get("total_gb", 0.0))
                minio_objects = int(m_meta.get("objects_count", 0))
            except Exception:
                pass

        cifs_free = round(max(cifs_total_gb - cifs_used_gb, 0.0), 1)
        cifs_percent = round((cifs_used_gb / cifs_total_gb) * 100.0, 1) if cifs_total_gb > 0 else 0.0

        minio_free = round(max(minio_total_gb - minio_used_gb, 0.0), 1)
        minio_percent = round((minio_used_gb / minio_total_gb) * 100.0, 1) if minio_total_gb > 0 else 0.0

        volumes = [{
            "name": "samba_datasets",
            "volume_name": "samba_datasets",
            "mount_path": "/mnt/datasets",
            "type": "CIFS/Samba",
            "status": "healthy" if cifs_mount_online else "offline",
            "total_gb": cifs_total_gb,
            "used_gb": cifs_used_gb,
            "free_gb": cifs_free,
            "percent_used": cifs_percent,
            "usage_percent": cifs_percent,
            "latency_ms": cifs_latency_ms,
            "permissions": cifs_perms,
        }]
        minio_buckets = [{
            "name": "train-service",
            "bucket_name": "train-service",
            "endpoint": minio_endpoint,
            "status": "healthy" if minio_online else "offline",
            "objects_count": minio_objects,
            "size_mb": round(minio_used_gb * 1024.0, 1),
            "total_gb": minio_total_gb,
            "used_gb": minio_used_gb,
            "free_gb": minio_free,
            "percent_used": minio_percent,
            "usage_percent": minio_percent,
            "latency_ms": minio_latency_ms,
        }]

        return {
            "status": "healthy" if (cifs_mount_online and minio_online) else "degraded",
            "overall_status": "healthy" if (cifs_mount_online and minio_online) else "degraded",
            "volumes": volumes,
            "minio_buckets": minio_buckets,
            "cifs_samba": {
                "status": "healthy" if cifs_mount_online else "offline",
                "mount_point": "/mnt/datasets",
                "share_path": f"//{settings.CONTROL_HOST}/datasets",
                "used_gb": cifs_used_gb,
                "free_gb": cifs_free,
                "total_gb": cifs_total_gb,
                "used_percent": cifs_percent,
                "latency_ms": cifs_latency_ms,
            },
            "minio_s3": {
                "status": "healthy" if minio_online else "offline",
                "endpoint": minio_endpoint,
                "bucket": "train-service",
                "used_gb": minio_used_gb,
                "free_gb": minio_free,
                "total_gb": minio_total_gb,
                "used_percent": minio_percent,
                "latency_ms": minio_latency_ms,
            },
            "last_checked": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "last_audited": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_cluster_storage_admin(self) -> Dict[str, Any]:
        """Backward-compatible alias for get_cluster_storage."""
        return self.get_cluster_storage()
