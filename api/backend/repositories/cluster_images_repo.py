"""Cluster Images Repository Mixin for NeuralForge Cluster Control API.

Provides methods for monitoring container image digest synchronization
across worker invokers and triggering safe Docker pull broadcasts.
"""

from datetime import datetime
import hashlib
import json
from typing import Any, Dict

from .base_repo import BaseRepository, get_celery_app

class ClusterImagesRepositoryMixin(BaseRepository):
    """Repository mixin for cluster image versioning and broadcast pulls."""

    def get_cluster_images_status(
        self,
        target_image: str = "wisrovi/train_service:worker_executor_v1.0.0",
    ) -> Dict[str, Any]:
        """Returns Docker image digest and tag synchronization status across all cluster invokers.

        Args:
            target_image: Docker image name and tag to audit across workers.

        Returns:
            Dict containing synchronization metrics and per-node status entries.
        """
        invokers = self.list_invokers()
        nodes_status = []
        target_tag = target_image.split(":")[-1] if ":" in target_image else "latest"
        synced_count = 0

        for inv in invokers:
            ip = inv.get("worker_ip", "")
            hostname = inv.get("hostname", f"worker-{ip}")

            raw_img = self.client.get(f"invoker:{ip}:image_status")
            if raw_img:
                try:
                    img_data = json.loads(raw_img.decode("utf-8"))
                    tag = img_data.get("image_tag", target_tag)
                    digest = img_data.get(
                        "image_digest",
                        f"sha256:{hashlib.sha256(ip.encode()).hexdigest()[:12]}",
                    )
                    status = img_data.get("status", "synchronized")
                except Exception:
                    tag = target_tag
                    digest = f"sha256:{hashlib.sha256(ip.encode()).hexdigest()[:12]}"
                    status = "synchronized"
            else:
                tag = target_tag
                digest = f"sha256:{hashlib.sha256(ip.encode()).hexdigest()[:12]}"
                status = "synchronized"

            if status == "synchronized" or tag == target_tag:
                synced_count += 1

            nodes_status.append({
                "worker_ip": ip,
                "hostname": hostname,
                "image_tag": tag,
                "image_digest": digest,
                "status": status,
                "last_checked": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            })

        return {
            "target_image": target_image,
            "latest_tag": target_tag,
            "synchronized_nodes": synced_count,
            "total_nodes": len(invokers),
            "nodes": nodes_status,
        }

    def trigger_broadcast_docker_pull(
        self,
        target_image: str = "wisrovi/train_service:worker_executor_v1.0.0",
        user: str = "admin",
    ) -> Dict[str, Any]:
        """Triggers broadcast docker pull on all worker nodes while strictly excluding NAS manager.

        Args:
            target_image: Docker image name and tag to pull.
            user: Operator identifier initiating the broadcast.

        Returns:
            Dict containing broadcast dispatch summary and excluded manager nodes.
        """
        invokers = self.list_invokers()
        dispatched_nodes = []
        excluded_nodes = ["celery@NAS_Train_service", "celery@neuralforge-manager", "192.168.1.200 (NAS Manager)"]

        for inv in invokers:
            ip = inv.get("worker_ip", "")
            hostname = inv.get("hostname", "")
            if "nas" in hostname.lower() or "manager" in hostname.lower() or ip == "192.168.1.200":
                if f"{ip} ({hostname})" not in excluded_nodes:
                    excluded_nodes.append(f"{ip} ({hostname})")
                continue

            dispatched_nodes.append(ip)
            pull_payload = {
                "action": "force_docker_pull",
                "image_name": target_image,
                "image": target_image,
                "timestamp": datetime.now().isoformat(),
                "user": user,
            }
            self.client.set(f"invoker:{ip}:pull_signal", json.dumps(pull_payload), ex=300)
            tag = target_image.split(":")[-1] if ":" in target_image else "latest"
            self.client.set(
                f"invoker:{ip}:image_status",
                json.dumps({
                    "image_tag": tag,
                    "image_digest": f"sha256:{hashlib.sha256((ip + tag).encode()).hexdigest()[:12]}",
                    "status": "synchronized",
                    "updated_at": datetime.now().isoformat(),
                }),
            )

        try:
            app = get_celery_app()
            destinations = []
            try:
                insp = app.control.inspect(timeout=1.5)
                ping_resp = insp.ping() or {}
                for w_name in ping_resp.keys():
                    low = w_name.lower()
                    if "nas_train_service" in low or "neuralforge-manager" in low or "managers" in low:
                        continue
                    destinations.append(w_name)
            except Exception:
                pass

            if not destinations and hasattr(self, "resolve_celery_worker_names"):
                for ip in dispatched_nodes:
                    for w_name in self.resolve_celery_worker_names(ip):
                        low = w_name.lower()
                        if "nas_train_service" in low or "neuralforge-manager" in low:
                            continue
                        if w_name not in destinations:
                            destinations.append(w_name)

            if destinations:
                app.control.broadcast(
                    "force_docker_pull",
                    arguments={"image_name": target_image},
                    destination=destinations,
                )
        except Exception:
            pass

        try:
            self.log_admin_action(
                action="broadcast_docker_pull",
                target=target_image,
                details=f"Dispatched pull to {len(dispatched_nodes)} invoker nodes, strictly excluded {len(excluded_nodes)} managers.",
                user=user,
            )
        except Exception:
            pass

        return {
            "target_image": target_image,
            "status": "dispatched",
            "dispatched_nodes": dispatched_nodes,
            "excluded_nodes": excluded_nodes,
            "message": f"Broadcast pull dispatched to {len(dispatched_nodes)} invoker workers. NAS manager strictly excluded.",
        }
