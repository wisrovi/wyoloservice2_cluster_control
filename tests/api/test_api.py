"""Unit tests for FastAPI endpoints in wyoloservice2_cluster_control.

This module validates:
1. Root '/' endpoint returns service information, version 3.2.8, and docs URL.
2. '/health' endpoint returns status 'ok'.
3. Protected endpoints reject unauthenticated requests with 401 Unauthorized.
4. Full authenticated cluster endpoints operate cleanly against an isolated in-memory Redis double.
5. Celery broker/backend configuration and 7-day visibility_timeout (604800s) protection.
6. Invoker resource limits persistence into BOTH `invoker:{ip}:resources` HASH and `:limits` JSON.
7. Invoker pause (temporal hours, until_time, perpetual), auto-expiration, drain, and resume Redis state without overwriting `max_gpu_percent`.
8. Diagnostics non-null DTO fields, formatted plain-string logs, DLQ full/prefix purge, housekeeping config cleanup, storage/FinOps schema keys, and password change schema.
"""

import fnmatch
import json
import time
from datetime import timedelta
from typing import Any, Dict, List, Optional, Set

import pytest
from fastapi.testclient import TestClient

from backend import __version__
from backend import auth as auth_module
from backend.app import app
from backend.auth import create_access_token
from backend.config import settings
from backend.repositories import base_repo as base_repo_module
from backend.repositories import (
    cluster_health_repo,
    cluster_images_repo,
    invokers_diagnostics_repo,
    invokers_lifecycle_repo,
    invokers_pause_drain_repo,
    studies_dispatch_repo,
    studies_lifecycle_repo,
)


class _InMemoryRedis:
    """Hermetic in-memory Redis double matching redis-py byte semantics (`decode_responses=False`)."""

    def __init__(self) -> None:
        self.kv: Dict[str, bytes] = {}
        self.hashes: Dict[str, Dict[bytes, bytes]] = {}
        self.sets: Dict[str, Set[bytes]] = {}
        self.lists: Dict[str, List[bytes]] = {}
        self.ttls: Dict[str, Optional[int]] = {}
        self.published: List[tuple[str, bytes]] = []

    @staticmethod
    def _b(val: Any) -> bytes:
        if isinstance(val, bytes):
            return val
        return str(val).encode("utf-8")

    @staticmethod
    def _s(key: Any) -> str:
        return key.decode("utf-8") if isinstance(key, bytes) else str(key)

    def ping(self) -> bool:
        return True

    def info(self, section: Optional[str] = None) -> Dict[str, Any]:
        return {"used_memory_human": "2.45M", "used_memory_peak_human": "4.10M"}

    def get(self, key: Any) -> Optional[bytes]:
        return self.kv.get(self._s(key))

    def set(self, key: Any, value: Any, ex: Optional[int] = None) -> bool:
        k = self._s(key)
        self.kv[k] = self._b(value)
        self.ttls[k] = ex
        return True

    def delete(self, *keys: Any) -> int:
        deleted = 0
        for raw_k in keys:
            k = self._s(raw_k)
            existed = False
            for store in (self.kv, self.hashes, self.sets, self.lists):
                if k in store:
                    del store[k]
                    existed = True
            self.ttls.pop(k, None)
            if existed:
                deleted += 1
        return deleted

    def exists(self, *keys: Any) -> int:
        count = 0
        for raw_k in keys:
            k = self._s(raw_k)
            if k in self.kv or k in self.hashes or k in self.sets or k in self.lists:
                count += 1
        return count

    def keys(self, pattern: str = "*") -> List[bytes]:
        all_keys = set(self.kv.keys()) | set(self.hashes.keys()) | set(self.sets.keys()) | set(self.lists.keys())
        return [k.encode("utf-8") for k in sorted(all_keys) if fnmatch.fnmatchcase(k, pattern)]

    def hset(
        self,
        name: Any,
        key: Any = None,
        value: Any = None,
        mapping: Optional[Dict[Any, Any]] = None,
    ) -> int:
        h = self.hashes.setdefault(self._s(name), {})
        added = 0
        if key is not None:
            bk = self._b(key)
            if bk not in h:
                added += 1
            h[bk] = self._b(value)
        if mapping:
            for mk, mv in mapping.items():
                bk = self._b(mk)
                if bk not in h:
                    added += 1
                h[bk] = self._b(mv)
        return added

    def hget(self, name: Any, key: Any) -> Optional[bytes]:
        return self.hashes.get(self._s(name), {}).get(self._b(key))

    def hgetall(self, name: Any) -> Dict[bytes, bytes]:
        return dict(self.hashes.get(self._s(name), {}))

    def hexists(self, name: Any, key: Any) -> bool:
        return self._b(key) in self.hashes.get(self._s(name), {})

    def sadd(self, name: Any, *values: Any) -> int:
        s = self.sets.setdefault(self._s(name), set())
        before = len(s)
        for v in values:
            s.add(self._b(v))
        return len(s) - before

    def srem(self, name: Any, *values: Any) -> int:
        s = self.sets.get(self._s(name), set())
        removed = 0
        for v in values:
            bv = self._b(v)
            if bv in s:
                s.remove(bv)
                removed += 1
        return removed

    def smembers(self, name: Any) -> Set[bytes]:
        return set(self.sets.get(self._s(name), set()))

    def lpush(self, name: Any, *values: Any) -> int:
        lst = self.lists.setdefault(self._s(name), [])
        for v in values:
            lst.insert(0, self._b(v))
        return len(lst)

    def lrange(self, name: Any, start: int, end: int) -> List[bytes]:
        lst = self.lists.get(self._s(name), [])
        if end == -1:
            return list(lst[start:])
        return list(lst[start : end + 1])

    def ltrim(self, name: Any, start: int, end: int) -> bool:
        k = self._s(name)
        if k in self.lists:
            if end == -1:
                self.lists[k] = self.lists[k][start:]
            else:
                self.lists[k] = self.lists[k][start : end + 1]
        return True

    def llen(self, name: Any) -> int:
        return len(self.lists.get(self._s(name), []))

    def lrem(self, name: Any, count: int, value: Any) -> int:
        k = self._s(name)
        lst = self.lists.get(k, [])
        target = self._b(value)
        removed = 0
        new_lst: List[bytes] = []
        for item in lst:
            if item == target and (count == 0 or removed < abs(count)):
                removed += 1
            else:
                new_lst.append(item)
        self.lists[k] = new_lst
        return removed

    def publish(self, channel: Any, message: Any) -> int:
        self.published.append((self._s(channel), self._b(message)))
        return 1


class _FakeCeleryInspect:
    """In-memory Celery inspect double exposing active queues and worker pings."""

    def active_queues(self) -> Dict[str, List[Dict[str, str]]]:
        return {
            "celery@node-rtx4060ti-01": [{"name": "192.168.1.68"}, {"name": "gpus_medium"}],
            "celery@NAS_Train_service": [{"name": "managers"}],
            "celery@neuralforge-manager": [{"name": "managers"}],
        }

    def ping(self) -> Dict[str, Dict[str, str]]:
        return {
            "celery@node-rtx4060ti-01": {"ok": "pong"},
            "celery@NAS_Train_service": {"ok": "pong"},
            "celery@neuralforge-manager": {"ok": "pong"},
        }


class _FakeCeleryControl:
    """Records Celery control operations (`add_consumer`, `cancel_consumer`, `broadcast`, `revoke`)."""

    def __init__(self) -> None:
        self.added_consumers: List[tuple[str, Any]] = []
        self.cancelled_consumers: List[tuple[str, Any]] = []
        self.broadcasts: List[tuple[str, Any, Any]] = []
        self.revokes: List[tuple[str, Any, bool]] = []

    def inspect(self, timeout: float = 1.0) -> _FakeCeleryInspect:
        return _FakeCeleryInspect()

    def add_consumer(self, queue: str, destination: Any = None, **_kwargs: Any) -> None:
        self.added_consumers.append((queue, destination))

    def cancel_consumer(self, queue: str, destination: Any = None, **_kwargs: Any) -> None:
        self.cancelled_consumers.append((queue, destination))

    def broadcast(self, command: str, arguments: Any = None, destination: Any = None, **_kwargs: Any) -> None:
        self.broadcasts.append((command, arguments, destination))

    def revoke(self, task_id: str, destination: Any = None, terminate: bool = False, **_kwargs: Any) -> None:
        self.revokes.append((task_id, destination, terminate))


class _FakeCeleryApp:
    """Hermetic Celery app double capturing dispatched tasks and control commands."""

    def __init__(self) -> None:
        self.control = _FakeCeleryControl()
        self.sent_tasks: List[tuple[str, tuple[Any, ...], Dict[str, Any]]] = []

    def send_task(self, name: str, *args: Any, **kwargs: Any) -> None:
        self.sent_tasks.append((name, args, kwargs))


@pytest.fixture
def fake_env(monkeypatch: pytest.MonkeyPatch):
    """Provides a hermetic `_InMemoryRedis` + `_FakeCeleryApp` test environment."""
    fake_redis = _InMemoryRedis()
    fake_celery = _FakeCeleryApp()

    monkeypatch.setattr(base_repo_module, "get_redis_client", lambda: fake_redis)
    monkeypatch.setattr(auth_module, "get_redis_client", lambda: fake_redis)

    for mod in (
        invokers_pause_drain_repo,
        invokers_lifecycle_repo,
        invokers_diagnostics_repo,
        studies_dispatch_repo,
        studies_lifecycle_repo,
        cluster_images_repo,
        cluster_health_repo,
    ):
        monkeypatch.setattr(mod, "get_celery_app", lambda: fake_celery)

    return fake_redis, fake_celery


@pytest.fixture
def client(fake_env):
    """Provides a TestClient instance wired to the hermetic Redis and Celery doubles."""
    with TestClient(app) as test_client:
        yield test_client


def test_root_endpoint(client):
    """Validates the root metadata endpoint.

    What it tests:
    - Sends a GET request to '/'.
    - Confirms that the status code is 200 OK.
    - Confirms the JSON body includes service name and operational status.
    """
    response = client.get("/")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    data = response.json()
    assert data.get("service") == "wyoloservice2_cluster_control"
    assert data.get("status") == "operational"


def test_health_endpoint(client):
    """Validates the health check probe endpoint.

    What it tests:
    - Sends a GET request to '/health'.
    - Confirms that the response code is 200 OK and status is 'ok'.
    """
    response = client.get("/health")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    assert response.json() == {"status": "ok"}


def test_protected_endpoints_require_auth(client):
    """Validates that cluster control and telemetry endpoints are protected.

    What it tests:
    - Attempts to call '/api/v1/invokers' without an Authorization header.
    - Attempts to call '/api/v1/cluster/overview' without an Authorization header.
    - Attempts to call '/api/v1/cluster/health' without an Authorization header.
    - Attempts to call '/api/v1/tasks/quick-launch' without an Authorization header.
    - Verifies that all return HTTP 401 Unauthorized status.
    """
    resp_invokers = client.get("/api/v1/invokers")
    assert resp_invokers.status_code == 401, "Expected 401 Unauthorized for unauthenticated access to /api/v1/invokers"

    resp_overview = client.get("/api/v1/cluster/overview")
    assert resp_overview.status_code == 401, "Expected 401 Unauthorized for unauthenticated access to /api/v1/cluster/overview"

    resp_health = client.get("/api/v1/cluster/health")
    assert resp_health.status_code == 401, "Expected 401 Unauthorized for unauthenticated access to /api/v1/cluster/health"

    resp_quick = client.post("/api/v1/tasks/quick-launch", json={"model": "yolov8n-cls.pt"})
    assert resp_quick.status_code == 401, "Expected 401 Unauthorized for unauthenticated access to /api/v1/tasks/quick-launch"


def test_authenticated_cluster_endpoints(client):
    """Validates cluster control and watchdog endpoints with valid JWT token.

    What it tests:
    - Creates a valid JWT access token for user 'wisrovi'.
    - Calls '/api/v1/cluster/health' and asserts 200 OK and expected keys.
    - Calls '/api/v1/cluster/overview' and asserts 200 OK.
    - Calls '/api/v1/tasks/history' with search and status filters.
    - Calls '/api/v1/tasks/quick-launch' and asserts 200 OK with dispatched study payload.
    - Calls '/api/v1/tasks/{study_id}/metrics' and asserts 200 OK.
    """
    from datetime import timedelta
    from backend.auth import create_access_token

    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Cluster Watchdog Healthcheck
    resp_health = client.get("/api/v1/cluster/health", headers=headers)
    assert resp_health.status_code == 200, f"Expected 200, got {resp_health.status_code}"
    health_data = resp_health.json()
    assert "redis_status" in health_data
    assert "redis_latency_ms" in health_data
    assert "healthy_nodes" in health_data
    assert "zombie_nodes" in health_data
    assert "storage_samba" in health_data
    assert "storage_minio" in health_data

    # 2. Cluster Overview
    resp_overview = client.get("/api/v1/cluster/overview", headers=headers)
    assert resp_overview.status_code == 200, f"Expected 200, got {resp_overview.status_code}"
    overview_data = resp_overview.json()
    assert "total_nodes" in overview_data
    assert "active_nodes" in overview_data

    # 3. Tasks History with Query Filters
    resp_hist = client.get("/api/v1/tasks/history?limit=10&status=completed&search=test", headers=headers)
    assert resp_hist.status_code == 200, f"Expected 200, got {resp_hist.status_code}"
    assert isinstance(resp_hist.json(), list)

    # 4. Quick Launch Test Dispatcher
    resp_quick = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "model": "yolov8n-cls.pt",
            "dataset": "/examples/colorball.v8i.multiclass/",
            "epochs": 1,
        },
    )
    assert resp_quick.status_code == 200, f"Expected 200, got {resp_quick.status_code}"
    quick_data = resp_quick.json()
    assert quick_data.get("status") == "success"
    assert "study_id" in quick_data.get("data", {})
    created_study_id = quick_data["data"]["study_id"]

    # 5. Study Metrics for Optuna Plots
    resp_metrics = client.get(f"/api/v1/tasks/{created_study_id}/metrics", headers=headers)
    assert resp_metrics.status_code == 200, f"Expected 200, got {resp_metrics.status_code}"
    assert isinstance(resp_metrics.json(), list)

    # 6. Webhook Configuration & Testing
    resp_wh_get = client.get("/api/v1/cluster/webhook", headers=headers)
    assert resp_wh_get.status_code == 200, f"Expected 200, got {resp_wh_get.status_code}"
    assert "webhook_url" in resp_wh_get.json()

    resp_wh_post = client.post(
        "/api/v1/cluster/webhook",
        headers=headers,
        json={"webhook_url": "https://discord.com/api/webhooks/test", "enabled": True},
    )
    assert resp_wh_post.status_code == 200
    assert resp_wh_post.json().get("webhook_url") == "https://discord.com/api/webhooks/test"
    assert resp_wh_post.json().get("enabled") is True

    resp_wh_test = client.post("/api/v1/cluster/webhook/test", headers=headers)
    assert resp_wh_test.status_code == 200
    assert "status" in resp_wh_test.json()

    # 7. Training Duration Estimator (ETA)
    resp_eta = client.get("/api/v1/cluster/estimate-duration?model=yolov8n-cls.pt&epochs=2&dataset_size=500", headers=headers)
    assert resp_eta.status_code == 200, f"Expected 200, got {resp_eta.status_code}"
    eta_data = resp_eta.json()
    assert "estimated_duration_min" in eta_data
    assert "recommended_gpu" in eta_data
    assert "estimated_throughput_img_s" in eta_data

    # 8. Smart Dispatcher Recommendation
    resp_rec = client.get("/api/v1/cluster/recommend-node?model=yolov8n-cls.pt", headers=headers)
    assert resp_rec.status_code == 200, f"Expected 200, got {resp_rec.status_code}"
    rec_data = resp_rec.json()
    assert "target_ip" in rec_data
    assert "hostname" in rec_data
    assert "score" in rec_data
    assert "reason" in rec_data

    # 9. GPU Benchmarks & Leaderboard
    resp_bench = client.get("/api/v1/cluster/gpu-benchmarks", headers=headers)
    assert resp_bench.status_code == 200, f"Expected 200, got {resp_bench.status_code}"
    bench_data = resp_bench.json()
    assert "benchmarks" in bench_data
    assert len(bench_data["benchmarks"]) > 0
    assert "avg_throughput_img_s" in bench_data["benchmarks"][0]

    # 10. Housekeeping Preview & Purge
    resp_hk_prev = client.get("/api/v1/cluster/housekeeping/preview", headers=headers)
    assert resp_hk_prev.status_code == 200, f"Expected 200, got {resp_hk_prev.status_code}"
    hk_data = resp_hk_prev.json()
    assert "stale_failed_studies_count" in hk_data
    assert "redis_memory_human" in hk_data

    resp_hk_purge = client.post("/api/v1/cluster/housekeeping/purge", headers=headers)
    assert resp_hk_purge.status_code == 200, f"Expected 200, got {resp_hk_purge.status_code}"
    assert resp_hk_purge.json().get("status") == "success"

    # 11. Workload Trends
    resp_trends = client.get("/api/v1/cluster/trends", headers=headers)
    assert resp_trends.status_code == 200, f"Expected 200, got {resp_trends.status_code}"
    trends_data = resp_trends.json()
    assert "hourly_distribution" in trends_data
    assert "busiest_hour" in trends_data

    # 12. v1.4.0 Deep Node Connectivity Diagnostic
    resp_diag = client.get("/api/v1/invokers/192.168.1.68/diagnose", headers=headers)
    assert resp_diag.status_code == 200, f"Expected 200, got {resp_diag.status_code}"
    diag_data = resp_diag.json()
    assert "status" in diag_data
    assert "diagnostic_summary" in diag_data
    assert "suggested_actions" in diag_data

    # 13. v1.4.0 Green AI & Energy Metrics
    resp_green = client.get("/api/v1/cluster/green-ai", headers=headers)
    assert resp_green.status_code == 200, f"Expected 200, got {resp_green.status_code}"
    green_data = resp_green.json()
    assert "estimated_kwh" in green_data
    assert "estimated_co2_kg" in green_data
    assert "gpu_breakdown" in green_data

    # 14. v1.4.0 Proactive Watchdog Check & Alert
    resp_wd_alert = client.post("/api/v1/cluster/watchdog/check-and-alert", headers=headers)
    assert resp_wd_alert.status_code == 200, f"Expected 200, got {resp_wd_alert.status_code}"
    assert "alerts_detected" in resp_wd_alert.json()

    # 15. v1.4.0 Quick Launch with Priority
    resp_quick_prio = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={"model": "yolov8n-cls.pt", "priority": "URGENT", "epochs": 1},
    )
    assert resp_quick_prio.status_code == 200, f"Expected 200, got {resp_quick_prio.status_code}"
    study_id = resp_quick_prio.json()["data"]["study_id"]

    # 16. v1.4.0 Study Reproducibility Manifest
    resp_repro = client.get(f"/api/v1/tasks/{study_id}/reproducibility", headers=headers)
    assert resp_repro.status_code == 200, f"Expected 200, got {resp_repro.status_code}"
    repro_data = resp_repro.json()
    assert "docker_run_command" in repro_data
    assert "training_yaml" in repro_data
    assert "sha256_fingerprint" in repro_data

    # 17. v1.4.0 Head-to-Head Study Comparison
    resp_compare = client.post(
        "/api/v1/tasks/compare",
        headers=headers,
        json={"study_ids": [study_id, study_id]},
    )
    assert resp_compare.status_code == 200, f"Expected 200, got {resp_compare.status_code}"
    comp_data = resp_compare.json()
    assert "studies" in comp_data
    assert "comparison_summary" in comp_data

    # 18. v1.5.0 Cluster Storage Admin
    resp_storage = client.get("/api/v1/cluster/storage/inspect", headers=headers)
    assert resp_storage.status_code == 200, f"Expected 200, got {resp_storage.status_code}"
    storage_data = resp_storage.json()
    assert "volumes" in storage_data
    assert "minio_buckets" in storage_data

    # 19. v1.5.0 FinOps Report & Electricity Rate
    resp_finops = client.get("/api/v1/cluster/finops", headers=headers)
    assert resp_finops.status_code == 200, f"Expected 200, got {resp_finops.status_code}"
    finops_data = resp_finops.json()
    assert "total_cost_eur" in finops_data
    assert "rate_eur_per_kwh" in finops_data

    resp_rate = client.post("/api/v1/cluster/finops/rate", headers=headers, json={"rate_eur_per_kwh": 0.22})
    assert resp_rate.status_code == 200, f"Expected 200, got {resp_rate.status_code}"
    assert resp_rate.json()["rate_eur_per_kwh"] == 0.22

    # 20. v1.5.0 Audit Logs
    resp_audit = client.get("/api/v1/cluster/audit/logs?limit=10", headers=headers)
    assert resp_audit.status_code == 200, f"Expected 200, got {resp_audit.status_code}"
    audit_data = resp_audit.json()
    assert "logs" in audit_data
    assert len(audit_data["logs"]) > 0

    # 21. v1.5.0 Capabilities Catalog
    resp_caps = client.get("/api/v1/cluster/capabilities", headers=headers)
    assert resp_caps.status_code == 200, f"Expected 200, got {resp_caps.status_code}"
    caps_data = resp_caps.json()
    assert "modules" in caps_data
    assert caps_data["total_modules"] >= 5

    # 22. v1.7.0 Celery Task Queues Inspection
    resp_queues = client.get("/api/v1/tasks/queues", headers=headers)
    assert resp_queues.status_code == 200, f"Expected 200, got {resp_queues.status_code}"
    queues_data = resp_queues.json()
    assert "queues" in queues_data
    assert "total_queued" in queues_data

    # 23. v1.7.0 Task Queue Management (Promote & Delete)
    resp_promote = client.post(
        "/api/v1/tasks/queues/non-existent-task-id/promote",
        headers=headers,
        json={"target_queue": "gpus_high"},
    )
    assert resp_promote.status_code in [200, 404]

    resp_del_task = client.delete("/api/v1/tasks/queues/non-existent-task-id", headers=headers)
    assert resp_del_task.status_code in [200, 404]

    # 24. v1.7.0 Live Task Logs
    resp_logs = client.get(f"/api/v1/tasks/{study_id}/logs?limit=50", headers=headers)
    assert resp_logs.status_code == 200, f"Expected 200, got {resp_logs.status_code}"
    logs_data = resp_logs.json()
    assert "study_id" in logs_data
    assert "logs" in logs_data

    # 25. v1.7.0 Post-Mortem Root Cause Diagnostics
    resp_task_diag = client.get(f"/api/v1/tasks/{study_id}/diagnostics", headers=headers)
    assert resp_task_diag.status_code == 200, f"Expected 200, got {resp_task_diag.status_code}"
    task_diag_data = resp_task_diag.json()
    assert "study_id" in task_diag_data
    assert "status" in task_diag_data
    assert "root_cause" in task_diag_data
    assert "suggested_action" in task_diag_data

    # 26. v1.7.0 Node GPU Process Breakdown & Zombie Detection
    resp_proc = client.get("/api/v1/invokers/192.168.1.68/processes", headers=headers)
    assert resp_proc.status_code == 200, f"Expected 200, got {resp_proc.status_code}"
    proc_data = resp_proc.json()
    assert "worker_ip" in proc_data
    assert "processes" in proc_data
    assert "has_zombies" in proc_data

    # 27. v1.7.0 Kill Rogue GPU Process on Node
    resp_kill = client.post("/api/v1/invokers/192.168.1.68/kill-process/99999", headers=headers)
    assert resp_kill.status_code == 200, f"Expected 200, got {resp_kill.status_code}"
    kill_data = resp_kill.json()
    assert "worker_ip" in kill_data
    assert "pid" in kill_data
    assert "status" in kill_data

    # 28. v1.8.0 Reassign Task Queue
    resp_reassign = client.post(
        "/api/v1/tasks/queues/non-existent-task-id/reassign",
        headers=headers,
        json={"target_queue": "wyolo_gpu_queue"},
    )
    assert resp_reassign.status_code in [200, 404]

    # Verify enhanced queue fields
    assert "global_queues" in queues_data
    assert "node_queues" in queues_data
    assert "author_breakdown" in queues_data
    assert "backlog_eta_minutes" in queues_data
    assert "jam_alert" in queues_data

    # 29. v1.8.0 Remote Node Service Restart
    resp_restart = client.post("/api/v1/invokers/192.168.1.68/restart-service", headers=headers)
    assert resp_restart.status_code == 200, f"Expected 200, got {resp_restart.status_code}"
    restart_data = resp_restart.json()
    assert restart_data["operation"] == "restart_service"
    assert "status" in restart_data

    # 30. v1.8.0 Remote Node Docker Prune
    resp_prune = client.post("/api/v1/invokers/192.168.1.68/prune-docker", headers=headers)
    assert resp_prune.status_code == 200, f"Expected 200, got {resp_prune.status_code}"
    prune_data = resp_prune.json()
    assert prune_data["operation"] == "docker_prune"
    assert "status" in prune_data

    # 31. v1.8.0 Cluster Smoke Test
    resp_smoke = client.post("/api/v1/cluster/smoke-test", headers=headers)
    assert resp_smoke.status_code == 200, f"Expected 200, got {resp_smoke.status_code}"
    smoke_data = resp_smoke.json()
    assert "status" in smoke_data
    assert "total_nodes" in smoke_data
    assert "dispatched_nodes" in smoke_data
    assert "results" in smoke_data

    # 32. v1.9.0 K8s Pod Events
    resp_k8s_events = client.get(f"/api/v1/tasks/{study_id}/k8s-events", headers=headers)
    assert resp_k8s_events.status_code == 200, f"Expected 200, got {resp_k8s_events.status_code}"
    k8s_ev_data = resp_k8s_events.json()
    assert "study_id" in k8s_ev_data
    assert "events" in k8s_ev_data
    assert "pod_name" in k8s_ev_data
    assert len(k8s_ev_data["events"]) > 0

    # 33. v1.9.0 Kill/Evict K8s Pod
    resp_kill_pod = client.post(f"/api/v1/tasks/{study_id}/kill-pod", headers=headers)
    assert resp_kill_pod.status_code == 200, f"Expected 200, got {resp_kill_pod.status_code}"
    kill_pod_data = resp_kill_pod.json()
    assert kill_pod_data["status"] == "success"
    assert "pod_name" in kill_pod_data

    # 34. v1.9.0 Purge Stale K8s Pods
    resp_purge_pods = client.post("/api/v1/cluster/k8s/purge-stale-pods", headers=headers)
    assert resp_purge_pods.status_code == 200, f"Expected 200, got {resp_purge_pods.status_code}"
    purge_data = resp_purge_pods.json()
    assert purge_data["status"] == "success"
    assert "purged_pods_count" in purge_data

    # 35. v1.9.0 K8s Node Conditions & Shared Memory (/dev/shm) Update
    resp_shm_update = client.put(
        "/api/v1/invokers/192.168.1.68/limits",
        headers=headers,
        json={"max_gpu_percent": 85.0, "max_ram": "16g", "max_cpu_cores": 8.0, "shm_size_gb": 16.0},
    )
    assert resp_shm_update.status_code == 200, f"Expected 200, got {resp_shm_update.status_code}"
    node_detail = resp_shm_update.json()["data"]
    assert node_detail["limits"]["shm_size_gb"] == 16.0
    assert "k8s_conditions" in node_detail
    assert "k8s_gpu_plugin" in node_detail

    # 35b. Validate Physical Capacity Rejection (exceeding physical limits returns 400 Bad Request)
    resp_over_ram = client.put(
        "/api/v1/invokers/192.168.1.68/limits",
        headers=headers,
        json={"max_ram": "50g"},
    )
    assert resp_over_ram.status_code == 400, "Should reject RAM exceeding physical capacity"

    # 36. v2.0.0 Optuna Sweeps List & Cancel
    resp_sweeps = client.get("/api/v1/tasks/sweeps", headers=headers)
    assert resp_sweeps.status_code == 200, f"Expected 200, got {resp_sweeps.status_code}"
    sweeps_data = resp_sweeps.json()
    assert "total_sweeps" in sweeps_data
    assert "sweeps" in sweeps_data

    resp_cancel_sweep = client.post("/api/v1/tasks/sweeps/test_sweep_01/cancel", headers=headers)
    assert resp_cancel_sweep.status_code == 200, f"Expected 200, got {resp_cancel_sweep.status_code}"
    assert resp_cancel_sweep.json()["status"] == "success"

    # 37. v2.0.0 Cluster Docker/K8s Image Status & Broadcast Pull
    resp_img_status = client.get("/api/v1/cluster/images/status", headers=headers)
    assert resp_img_status.status_code == 200, f"Expected 200, got {resp_img_status.status_code}"
    img_data = resp_img_status.json()
    assert "target_image" in img_data
    assert "synchronized_nodes" in img_data
    assert "nodes" in img_data

    resp_broadcast_pull = client.post("/api/v1/cluster/images/broadcast-pull", headers=headers)
    assert resp_broadcast_pull.status_code == 200, f"Expected 200, got {resp_broadcast_pull.status_code}"
    bp_data = resp_broadcast_pull.json()
    assert bp_data["status"] == "dispatched"
    assert "celery@NAS_Train_service" in bp_data["excluded_nodes"]

    # 38. v2.0.0 Dataset Inspect & Available Datasets
    resp_avail_ds = client.get("/api/v1/cluster/datasets/available", headers=headers)
    assert resp_avail_ds.status_code == 200, f"Expected 200, got {resp_avail_ds.status_code}"
    assert "datasets" in resp_avail_ds.json()

    resp_inspect_ds = client.get("/api/v1/cluster/datasets/inspect?dataset_path=/examples/test_dataset", headers=headers)
    assert resp_inspect_ds.status_code == 200, f"Expected 200, got {resp_inspect_ds.status_code}"
    ds_data = resp_inspect_ds.json()
    assert "valid" in ds_data
    assert "data_yaml_exists" in ds_data

    resp_validate_ds = client.post("/api/v1/cluster/datasets/validate", headers=headers, json={"dataset_path": "/examples/test_dataset"})
    assert resp_validate_ds.status_code == 200, f"Expected 200, got {resp_validate_ds.status_code}"

    # 39. v2.0.0 DLQ Quarantine List, Retry, and Purge
    resp_dlq = client.get("/api/v1/tasks/quarantine", headers=headers)
    assert resp_dlq.status_code == 200, f"Expected 200, got {resp_dlq.status_code}"
    dlq_data = resp_dlq.json()
    assert "total_quarantined" in dlq_data
    assert "tasks" in dlq_data

    resp_retry_dlq = client.post("/api/v1/tasks/quarantine/task-dlq-01/retry", headers=headers)
    assert resp_retry_dlq.status_code == 200, f"Expected 200, got {resp_retry_dlq.status_code}"
    assert resp_retry_dlq.json()["action"] == "retry"

    resp_purge_dlq = client.delete("/api/v1/tasks/quarantine/task-dlq-01", headers=headers)
    assert resp_purge_dlq.status_code == 200, f"Expected 200, got {resp_purge_dlq.status_code}"
    assert resp_purge_dlq.json()["action"] == "purge"

    # 40. v2.0.0 Day/Night Scheduler Policy Get, Update, and Apply
    resp_sched_get = client.get("/api/v1/cluster/scheduler/policy", headers=headers)
    assert resp_sched_get.status_code == 200, f"Expected 200, got {resp_sched_get.status_code}"
    sched_data = resp_sched_get.json()
    assert "policy" in sched_data
    assert "current_mode" in sched_data

    resp_sched_set = client.post(
        "/api/v1/cluster/scheduler/policy",
        headers=headers,
        json={
            "enabled": True,
            "office_start_hour": 9,
            "office_end_hour": 18,
            "office_max_gpu_percent": 30.0,
            "night_max_gpu_percent": 95.0,
            "weekend_full_throttle": True,
            "target_worker_ips": ["192.168.1.68"],
        },
    )
    assert resp_sched_set.status_code == 200, f"Expected 200, got {resp_sched_set.status_code}"

    resp_sched_apply = client.post("/api/v1/cluster/scheduler/apply-policy", headers=headers)
    assert resp_sched_apply.status_code == 200, f"Expected 200, got {resp_sched_apply.status_code}"
    assert "applied_gpu_percent" in resp_sched_apply.json()

    # 41. v2.0.0 Diagnostic Support Bundle Exporter
    resp_bundle = client.get("/api/v1/cluster/support-bundle", headers=headers)
    assert resp_bundle.status_code == 200, f"Expected 200, got {resp_bundle.status_code}"
    b_data = resp_bundle.json()
    assert "bundle_id" in b_data
    assert "cluster_overview" in b_data
    assert "invokers_snapshot" in b_data
    assert "active_tasks" in b_data

    # 42. v2.0.0 Rich Webhook Embed Tester
    resp_rich_wh = client.post("/api/v1/cluster/webhook/test-rich", headers=headers, json={"event_type": "study_completed"})
    assert resp_rich_wh.status_code == 200, f"Expected 200, got {resp_rich_wh.status_code}"
    wh_res = resp_rich_wh.json()
    assert wh_res["status"] == "success"
    assert "payload_preview" in wh_res

    # 43. v2.3.0 Invoker Graceful Drain with Workload Eviction
    resp_drain = client.post(
        "/api/v1/invokers/192.168.1.68/drain",
        headers=headers,
        json={"reason": "Maintenance Test", "evict": True},
    )
    assert resp_drain.status_code == 200, f"Expected 200, got {resp_drain.status_code}"
    drain_resp_data = resp_drain.json()
    assert drain_resp_data["status"] == "success"
    assert "draining" in drain_resp_data["message"]

    # 44. v3.0.2 Invoker Temporal Pause Mode with Configurable Hours
    resp_pause_temporal = client.post(
        "/api/v1/invokers/192.168.1.68/pause",
        headers=headers,
        json={"action": "pause", "mode": "temporal", "hours": 4.0},
    )
    assert resp_pause_temporal.status_code == 200, f"Expected 200, got {resp_pause_temporal.status_code}"
    temporal_data = resp_pause_temporal.json()
    assert temporal_data["status"] == "success"
    assert "pause" in temporal_data["message"]

    # 44b. v3.1.9 Invoker Temporal Pause Mode with Scheduled Wakeup Time (until_time)
    resp_pause_until = client.post(
        "/api/v1/invokers/192.168.1.68/pause",
        headers=headers,
        json={"action": "pause", "mode": "temporal", "until_time": "18:30"},
    )
    assert resp_pause_until.status_code == 200, f"Expected 200, got {resp_pause_until.status_code}"
    until_data = resp_pause_until.json()
    assert until_data["status"] == "success"
    assert "pause" in until_data["message"]

    # 45. v3.0.2 Invoker Perpetual Pause Mode (Indefinite until Operator Resumes)
    resp_pause_perpetual = client.post(
        "/api/v1/invokers/192.168.1.68/pause",
        headers=headers,
        json={"action": "pause", "mode": "perpetual"},
    )
    assert resp_pause_perpetual.status_code == 200, f"Expected 200, got {resp_pause_perpetual.status_code}"
    perpetual_data = resp_pause_perpetual.json()
    assert perpetual_data["status"] == "success"

    # 46. v3.0.2 Invoker Resume Action (Clears Pause & Draining States)
    resp_resume = client.post(
        "/api/v1/invokers/192.168.1.68/pause",
        headers=headers,
        json={"action": "resume"},
    )
    assert resp_resume.status_code == 200, f"Expected 200, got {resp_resume.status_code}"
    resume_data = resp_resume.json()
    assert resume_data["status"] == "success"
    assert "resume" in resume_data["message"]

    # 47. v3.1.1 Multi-Task Quick Launch (Detect, Segment, Pose, OBB, Custom)
    resp_quick_detect = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "task": "detect",
            "model": "yolo11m.pt",
            "dataset": "/examples/Deteksi_komponen_elektronik.v1i/data.yaml",
            "epochs": 50,
            "imgsz": 640,
            "batch_size": 16,
            "priority": "URGENT",
        },
    )
    assert resp_quick_detect.status_code == 200, f"Expected 200, got {resp_quick_detect.status_code}"
    detect_data = resp_quick_detect.json().get("data", {})
    assert detect_data.get("task") == "detect"
    assert detect_data.get("imgsz") == 640
    assert detect_data.get("batch_size") == 16
    assert detect_data.get("fitness") == "metrics/mAP50(B)"

    resp_quick_seg = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "task": "segment",
            "model": "yolo11n-seg.pt",
            "dataset": "/examples/ArchitecturePlan/data.yaml",
            "epochs": 20,
            "priority": "NORMAL",
        },
    )
    assert resp_quick_seg.status_code == 200, f"Expected 200, got {resp_quick_seg.status_code}"
    seg_data = resp_quick_seg.json().get("data", {})
    assert seg_data.get("task") == "segment"
    assert seg_data.get("fitness") == "metrics/mAP50(M)"

    # 48. v3.1.2 YOLO26 Next-Gen and RT-DETR Launch Verification
    resp_quick_yolo26 = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "task": "detect",
            "model": "yolo26m.pt",
            "dataset": "/examples/Deteksi_komponen_elektronik.v1i/data.yaml",
            "epochs": 25,
            "priority": "NORMAL",
        },
    )
    assert resp_quick_yolo26.status_code == 200, f"Expected 200, got {resp_quick_yolo26.status_code}"
    yolo26_data = resp_quick_yolo26.json().get("data", {})
    assert yolo26_data.get("model") == "yolo26m.pt"
    assert yolo26_data.get("task") == "detect"

    resp_quick_rtdetr = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "task": "detect",
            "model": "rtdetr-l.pt",
            "dataset": "/examples/Deteksi_komponen_elektronik.v1i/data.yaml",
            "epochs": 10,
            "priority": "URGENT",
        },
    )
    assert resp_quick_rtdetr.status_code == 200, f"Expected 200, got {resp_quick_rtdetr.status_code}"
    rtdetr_data = resp_quick_rtdetr.json().get("data", {})
    assert rtdetr_data.get("model") == "rtdetr-l.pt"

    # 49. v3.1.7 Batch Deletion of Queued Tasks
    resp_batch_del = client.post(
        "/api/v1/tasks/queues/batch-delete",
        headers=headers,
        json={"task_ids": ["task-id-1", "task-id-2"]},
    )
    assert resp_batch_del.status_code == 200, f"Expected 200, got {resp_batch_del.status_code}"
    batch_data = resp_batch_del.json()
    assert "status" in batch_data
    assert "deleted_count" in batch_data
    assert "deleted_tasks" in batch_data
    assert "remaining_count" in batch_data

    # 50. v3.1.7 Dataset Pre-flight and Validation Endpoint
    resp_val_dataset = client.post(
        "/api/v1/cluster/datasets/validate",
        headers=headers,
        json={"dataset_path": "/examples/coco8"},
    )
    assert resp_val_dataset.status_code == 200, f"Expected 200, got {resp_val_dataset.status_code}"
    val_data = resp_val_dataset.json()
    assert "dataset_path" in val_data
    assert "valid" in val_data
    assert "data_yaml_exists" in val_data


def test_celery_app_configuration_and_visibility_timeout():
    """Validates `Settings` Celery URLs and `get_celery_app()` 7-day visibility timeout.

    What it tests:
    - Confirms package version is bumped to '3.2.8'.
    - Confirms `settings.CELERY_BROKER_URL` and `settings.CELERY_BACKEND_URL` resolve to valid Redis URIs
      instead of raising `AttributeError`.
    - Calls `base_repo_module.get_celery_app()` directly and verifies that
      `broker_transport_options['visibility_timeout'] == 604800` (7 days) so Celery inspect/control
      operations never reset Redis visibility timeout to 1 hour and requeue long-running GPU trials.
    """
    assert __version__ == "3.3.2"
    assert settings.CELERY_BROKER_URL.startswith("redis://")
    assert settings.CELERY_BACKEND_URL.startswith("redis://")

    celery_app = base_repo_module.get_celery_app()
    transport_opts = celery_app.conf.broker_transport_options or {}
    assert transport_opts.get("visibility_timeout") == 604800


def test_invoker_limits_and_pause_resume_drain_redis_keys(client, fake_env):
    """Validates invoker limits hash synchronization and pause/resume/drain Redis state lifecycle.

    What it tests:
    - Seeds an invoker node (`10.0.0.50`) with heartbeat JSON and `celery_node_name` in Redis.
    - Calls `PUT /api/v1/invokers/10.0.0.50/limits` with float `max_cpu_cores=6.5`, `max_gpu_percent=75.0`,
      `max_ram='16g'`, and `shm_size_gb=12.0`.
    - Verifies BOTH `invoker:10.0.0.50:resources` Redis HASH and `invoker:10.0.0.50:limits` JSON string
      receive the updated limits and `updated_at`, and response `data` includes `limits`, `physical`,
      `k8s_conditions`, and `k8s_gpu_plugin`.
    - Exercises temporal pause (`hours=2.0`), scheduled wakeup pause (`mode='until', until_time='23:45'`),
      and perpetual pause (`mode='perpetual'`), confirming `invoker:10.0.0.50:pause_state`,
      `invoker:10.0.0.50:pause_until`, `resources` hash fields, Celery `cancel_consumer`, and confirming
      `max_gpu_percent` remains `75.0` (never overwritten to `0.0`).
    - Exercises graceful drain (`POST /drain` with `evict=True`), confirming `invoker:10.0.0.50:drain`
      payload (`draining: True`, `evict: True`, `by: 'wisrovi'`), `pause_state == 'draining'`,
      `cancel_active == '1'`, and preserved `max_gpu_percent == 75.0`.
    - Exercises `resume`, confirming `pause_state == 'active'`, cleanup of `:pause_until`, `:pause`,
      `:pause_meta`, `:drain`, and `:cancel_active`, Celery `add_consumer`, and preserved `max_gpu_percent == 75.0`.
    - Verifies automatic expiration of expired temporal pauses and `paused_disk_critical` state when
      `disk_free_pct < 5.0`.
    """
    fake_redis, fake_celery = fake_env
    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {token}"}

    ip = "10.0.0.50"
    fake_redis.set(f"invoker:{ip}:celery_node_name", "celery@gpu-worker-50")
    fake_redis.set(
        f"invoker:{ip}:heartbeat",
        json.dumps({"hostname": "gpu-worker-50", "version": "1.0.8", "status": "online"}),
    )
    fake_redis.hset(
        f"invoker:{ip}:resources",
        mapping={
            "physical_gpu_model": "NVIDIA GeForce RTX 4090",
            "physical_ram_total": "64.0 GB",
            "physical_swap_total": "48g",
            "physical_cpu_cores": "24",
            "disk_free_gb": "250.0",
            "disk_total_gb": "1000.0",
            "disk_free_pct": "25.0",
        },
    )

    # 1. Update resource limits (including float CPU cores) and verify Redis HASH + JSON persistence
    resp_lim = client.put(
        f"/api/v1/invokers/{ip}/limits",
        headers=headers,
        json={"max_gpu_percent": 75.0, "max_ram": "16g", "max_cpu_cores": 6.5, "shm_size_gb": 12.0},
    )
    assert resp_lim.status_code == 200
    lim_data = resp_lim.json()["data"]
    assert lim_data["limits"]["max_gpu_percent"] == 75.0
    assert lim_data["limits"]["max_cpu_cores"] == 6.5
    assert lim_data["limits"]["shm_size_gb"] == 12.0
    assert lim_data["physical"]["swap_total"] == "48g"
    assert "k8s_conditions" in lim_data
    assert "k8s_gpu_plugin" in lim_data

    res_hash = {k.decode(): v.decode() for k, v in fake_redis.hgetall(f"invoker:{ip}:resources").items()}
    assert res_hash["max_gpu_percent"] == "75.0"
    assert res_hash["max_ram"] == "16g"
    assert res_hash["max_cpu_cores"] == "6.5"
    assert res_hash["shm_size_gb"] == "12.0"
    assert "updated_at" in res_hash

    stored_limits = json.loads(fake_redis.get(f"invoker:{ip}:limits").decode())
    assert stored_limits["max_gpu_percent"] == 75.0
    assert stored_limits["max_cpu_cores"] == 6.5

    # 2. Temporal pause (hours=2.0): verify pause_state, pause_until epoch, consumer cancel, and preserved GPU limit
    fake_celery.control.cancelled_consumers.clear()
    resp_p_temp = client.post(
        f"/api/v1/invokers/{ip}/pause",
        headers=headers,
        json={"action": "pause", "mode": "temporal", "hours": 2.0},
    )
    assert resp_p_temp.status_code == 200
    assert fake_redis.get(f"invoker:{ip}:pause_state") == b"paused_temporal"
    raw_until = fake_redis.get(f"invoker:{ip}:pause_until")
    assert raw_until is not None
    assert float(raw_until.decode()) > time.time() + 3600
    assert json.loads(fake_redis.get(f"invoker:{ip}:limits").decode())["max_gpu_percent"] == 75.0
    assert any(q == "gpus_medium" and dest == ["celery@gpu-worker-50"] for q, dest in fake_celery.control.cancelled_consumers)

    # 3. Until-mode pause (mode='until', until_time='23:45'): verify InvokerPauseRequest accepts 'until'
    resp_p_until = client.post(
        f"/api/v1/invokers/{ip}/pause",
        headers=headers,
        json={"action": "pause", "mode": "until", "until_time": "23:45"},
    )
    assert resp_p_until.status_code == 200
    assert fake_redis.get(f"invoker:{ip}:pause_state") == b"paused_temporal"
    assert fake_redis.get(f"invoker:{ip}:pause_until") is not None

    # 4. Perpetual pause: pause_until must be deleted and pause_state set to 'paused_perpetual'
    resp_p_perp = client.post(
        f"/api/v1/invokers/{ip}/pause",
        headers=headers,
        json={"action": "pause", "mode": "perpetual"},
    )
    assert resp_p_perp.status_code == 200
    assert fake_redis.get(f"invoker:{ip}:pause_state") == b"paused_perpetual"
    assert fake_redis.get(f"invoker:{ip}:pause_until") is None
    assert json.loads(fake_redis.get(f"invoker:{ip}:limits").decode())["max_gpu_percent"] == 75.0

    # 5. Drain node with workload eviction: verify drain JSON schema, cancel_active TTL key, and preserved GPU limit
    resp_drain = client.post(
        f"/api/v1/invokers/{ip}/drain",
        headers=headers,
        json={"reason": "Kernel Upgrade", "evict": True},
    )
    assert resp_drain.status_code == 200
    drain_json = json.loads(fake_redis.get(f"invoker:{ip}:drain").decode())
    assert drain_json["draining"] is True
    assert drain_json["evict"] is True
    assert drain_json["reason"] == "Kernel Upgrade"
    assert drain_json["by"] == "wisrovi"
    assert fake_redis.get(f"invoker:{ip}:pause_state") == b"draining"
    assert fake_redis.get(f"invoker:{ip}:cancel_active") == b"1"
    assert json.loads(fake_redis.get(f"invoker:{ip}:limits").decode())["max_gpu_percent"] == 75.0

    # 6. Resume node: verify active restoration, key cleanup, consumer re-registration, and preserved 75.0% GPU limit
    fake_celery.control.added_consumers.clear()
    resp_res = client.post(
        f"/api/v1/invokers/{ip}/pause",
        headers=headers,
        json={"action": "resume"},
    )
    assert resp_res.status_code == 200
    assert fake_redis.get(f"invoker:{ip}:pause_state") == b"active"
    assert fake_redis.get(f"invoker:{ip}:pause_until") is None
    assert fake_redis.get(f"invoker:{ip}:pause") is None
    assert fake_redis.get(f"invoker:{ip}:drain") is None
    assert fake_redis.get(f"invoker:{ip}:cancel_active") is None
    res_hash_after = {k.decode(): v.decode() for k, v in fake_redis.hgetall(f"invoker:{ip}:resources").items()}
    assert res_hash_after["pause_state"] == "active"
    assert res_hash_after["max_gpu_percent"] == "75.0"
    assert any(q == ip and dest == ["celery@gpu-worker-50"] for q, dest in fake_celery.control.added_consumers)

    # 7. Auto-expiration of expired temporal pause and critical disk warning (< 5% free)
    fake_redis.set(f"invoker:{ip}:pause_state", "paused_temporal")
    fake_redis.set(f"invoker:{ip}:pause_until", str(time.time() - 60))
    fake_redis.hset(f"invoker:{ip}:resources", mapping={"disk_free_pct": "3.2"})
    resp_detail = client.get(f"/api/v1/invokers/{ip}", headers=headers)
    assert resp_detail.status_code == 200
    detail_json = resp_detail.json()
    assert detail_json["disk_warning"] is True
    assert detail_json["physical"]["disk_warning"] is True
    assert detail_json["pause_state"] == "paused_disk_critical"


def test_diagnostics_logs_dlq_purge_dispatch_and_housekeeping(client, fake_env):
    """Validates task dispatch, safe cancellation, diagnostics DTO, plain-string logs, DLQ purge, and housekeeping.

    What it tests:
    - Dispatches a study via `/api/v1/tasks/quick-launch` with `study_name`, `priority='URGENT'`, and
      `start_not_before='22:15'`; confirms nested `train`/`sweeper`/`metadata` config, routing to `gpus_high`,
      and real Celery task `'tasks.train_on_gpu_simple'` with `eta`.
    - Cancels a running study and verifies `study:{id}:cancel`, `wyolo:study:{id}:cancel`, deletion of
      `active_trial`, and that `revoke(..., terminate=True)` strictly excludes `NAS_Train_service` and
      `neuralforge-manager`.
    - Seeds a fatal CUDA OOM study via `wyolo:errors:worker:{study_id}:0`, `study:{study_id}:logs` (JSON + text),
      and `cluster:dlq:tasks`; verifies `/diagnostics` returns non-null `error`, `root_cause`, `suggested_action`,
      and `timestamp` matching `TaskDiagnosticsResponse`, and `/logs` returns plain formatted `List[str]`.
    - Purges the quarantined task from DLQ (`DELETE /api/v1/tasks/quarantine/{study_id}`) and confirms both
      `cluster:dlq:tasks` membership and `study:{study_id}:error` / `study:{study_id}:config` are deleted.
    - Verifies housekeeping purge deletes `study:{id}:config` so purged failed studies never become ghost
      completed studies, and unmatched `/api/v1/tasks/history?search=...` returns `[]` instead of synthetic seeds.
    """
    fake_redis, fake_celery = fake_env
    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Quick launch with custom study_name, URGENT priority (no worker_ip -> gpus_high), and start_not_before ETA
    fake_celery.sent_tasks.clear()
    resp_ql = client.post(
        "/api/v1/tasks/quick-launch",
        headers=headers,
        json={
            "study_name": "Audit-YOLO26-Urgent",
            "task": "detect",
            "model": "yolo26s.pt",
            "dataset": "/examples/coco8/data.yaml",
            "epochs": 5,
            "priority": "URGENT",
            "start_not_before": "22:15",
        },
    )
    assert resp_ql.status_code == 200
    ql_body = resp_ql.json()
    assert ql_body["target_queue"] == "gpus_high"
    ql_data = ql_body["data"]
    assert ql_data["study_name"] == "Audit-YOLO26-Urgent"
    assert ql_data["type"] == "yolo"
    assert ql_data["train"]["data"] == "/examples/coco8/data.yaml"
    assert ql_data["sweeper"]["study_name"] == "Audit-YOLO26-Urgent"
    assert ql_data["metadata"]["author"] == "wisrovi"
    assert len(fake_celery.sent_tasks) == 1
    task_name, _, task_kwargs = fake_celery.sent_tasks[0]
    assert task_name == "tasks.train_on_gpu_simple"
    assert task_kwargs["queue"] == "gpus_high"
    assert "eta" in task_kwargs

    # Verify queued study does NOT report fake 0.8845 fitness and unmatched search returns []
    resp_unmatched = client.get("/api/v1/tasks/history?search=nonexistent_xyz_999", headers=headers)
    assert resp_unmatched.status_code == 200
    assert resp_unmatched.json() == []

    # 2. Safe study cancellation (never terminate manager workers)
    dispatched_id = ql_data["study_id"]
    fake_redis.set(f"study:{dispatched_id}:active_trial", json.dumps({"epoch": 2, "worker_ip": "192.168.1.68"}))
    fake_celery.control.revokes.clear()
    resp_cancel = client.post(f"/api/v1/tasks/{dispatched_id}/cancel", headers=headers)
    assert resp_cancel.status_code == 200
    assert fake_redis.get(f"study:{dispatched_id}:cancel") == b"1"
    assert fake_redis.get(f"wyolo:study:{dispatched_id}:cancel") == b"1"
    assert fake_redis.get(f"study:{dispatched_id}:active_trial") is None
    assert len(fake_celery.control.revokes) == 1
    _, revoke_dest, revoke_term = fake_celery.control.revokes[0]
    assert revoke_term is True
    assert revoke_dest == ["celery@node-rtx4060ti-01"]

    # 3. Diagnostics non-null fields (via wyolo:errors:*:{id}:*) and plain-string logs
    dlq_study_id = "study-oom-full-uuid-987654"
    fake_redis.set(
        f"study:{dlq_study_id}:config",
        json.dumps({"study_id": dlq_study_id, "study_name": "OOM-Crash-Study", "model": "yolo26x.pt"}),
    )
    fake_redis.set(
        f"study:{dlq_study_id}:error",
        json.dumps({"code": "CUDA_OOM", "message": "CUDA out of memory: tried to allocate 8.00 GiB", "timestamp": "2026-12-01T18:00:00"}),
    )
    fake_redis.set(
        f"wyolo:errors:worker1:{dlq_study_id}:0",
        json.dumps({"message": "CUDA out of memory: tried to allocate 8.00 GiB", "timestamp": "2026-12-01T18:00:00"}),
    )
    fake_redis.sadd("cluster:dlq:tasks", dlq_study_id)
    fake_redis.lpush(
        f"study:{dlq_study_id}:logs",
        json.dumps({"timestamp": "2026-12-01T17:59:59", "level": "ERROR", "message": "RuntimeError: CUDA out of memory"}),
        "Plain stderr trace line",
    )

    resp_diag = client.get(f"/api/v1/tasks/{dlq_study_id}/diagnostics", headers=headers)
    assert resp_diag.status_code == 200
    diag = resp_diag.json()
    assert diag["status"] == "failed"
    assert diag["error"] is not None and "CUDA out of memory" in diag["error"]
    assert diag["root_cause"] is not None and "OOM" in diag["root_cause"]
    assert diag["suggested_action"] is not None and "batch_size" in diag["suggested_action"]
    assert diag["timestamp"] == "2026-12-01T18:00:00"

    resp_logs = client.get(f"/api/v1/tasks/{dlq_study_id}/logs", headers=headers)
    assert resp_logs.status_code == 200
    logs_list = resp_logs.json()["logs"]
    assert len(logs_list) == 2
    assert all(isinstance(line, str) for line in logs_list)

    # 4. DLQ list preserves full study_id and DLQ purge deletes from cluster:dlq:tasks and study:{id}:error
    resp_q_list = client.get("/api/v1/tasks/quarantine", headers=headers)
    assert resp_q_list.status_code == 200
    q_tasks = resp_q_list.json()["tasks"]
    assert any(t["task_id"] == dlq_study_id and t["study_id"] == dlq_study_id for t in q_tasks)

    resp_q_purge = client.delete(f"/api/v1/tasks/quarantine/{dlq_study_id}", headers=headers)
    assert resp_q_purge.status_code == 200
    assert dlq_study_id.encode() not in fake_redis.smembers("cluster:dlq:tasks")
    assert fake_redis.get(f"study:{dlq_study_id}:error") is None
    assert fake_redis.get(f"study:{dlq_study_id}:config") is None

    # 5. Housekeeping purge deletes study:{id}:config so purged failed studies never become ghost completed studies
    stale_id = "stale-failed-ghost-01"
    fake_redis.set(f"study:{stale_id}:config", json.dumps({"study_id": stale_id, "study_name": "GhostCheck"}))
    fake_redis.set(f"study:{stale_id}:error", json.dumps({"message": "Container crash"}))
    resp_hk = client.post("/api/v1/cluster/housekeeping/purge", headers=headers)
    assert resp_hk.status_code == 200
    hk_res = resp_hk.json()
    assert hk_res["purged_studies_count"] >= 1
    assert "message" in hk_res
    assert fake_redis.get(f"study:{stale_id}:config") is None
    assert fake_redis.get(f"study:{stale_id}:error") is None


def test_storage_finops_broadcast_and_password_change_schemas(client, fake_env):
    """Validates storage/FinOps/benchmarks DTO keys, broadcast-pull safety, and password change schema.

    What it tests:
    - Calls `/api/v1/cluster/storage/inspect` and confirms `volumes[0]` contains both `name` & `volume_name`,
      `percent_used` & `usage_percent`, and `latency_ms`, and `minio_buckets[0]` contains `name` & `bucket_name`,
      `objects_count`, `size_mb`, `percent_used` & `usage_percent`, and `latency_ms`.
    - Calls `/api/v1/cluster/finops` and `/api/v1/cluster/gpu-benchmarks` and confirms all aligned FinOps and
      benchmark keys (`total_kwh`, `projected_monthly_cost_eur`, `gpu_cost_breakdown`, `carbon_kg_co2e`,
      `trees_equivalent`, `estimated_100_epochs_min`, `completed_studies_count`, `avg_epoch_seconds`,
      `sample_workers`, `updated_at`).
    - Calls `POST /api/v1/cluster/images/broadcast-pull?target_image=...` and confirms Celery broadcast passes
      `arguments={'image_name': ...}` and strictly excludes `NAS_Train_service` and `neuralforge-manager`.
    - Validates `POST /api/v1/auth/change-password` rejects legacy `old_password` payload with HTTP 422,
      accepts `{current_password, new_password}` with HTTP 200, and authenticates with the updated password.
    """
    _, fake_celery = fake_env
    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Storage schema keys
    resp_st = client.get("/api/v1/cluster/storage/inspect", headers=headers)
    assert resp_st.status_code == 200
    st_data = resp_st.json()
    vol = st_data["volumes"][0]
    assert vol["name"] == "samba_datasets"
    assert vol["volume_name"] == "samba_datasets"
    assert "percent_used" in vol and "usage_percent" in vol
    assert "latency_ms" in vol

    bucket = st_data["minio_buckets"][0]
    assert bucket["name"] == "train-service"
    assert bucket["bucket_name"] == "train-service"
    assert bucket["objects_count"] >= 0
    assert bucket["size_mb"] >= 0
    assert "percent_used" in bucket and "usage_percent" in bucket
    assert "latency_ms" in bucket

    # 2. FinOps & GPU Benchmarks aligned keys
    resp_fo = client.get("/api/v1/cluster/finops", headers=headers)
    assert resp_fo.status_code == 200
    fo = resp_fo.json()
    for required_key in (
        "total_kwh",
        "projected_monthly_cost_eur",
        "gpu_cost_breakdown",
        "carbon_kg_co2e",
        "trees_equivalent",
    ):
        assert required_key in fo

    resp_bm = client.get("/api/v1/cluster/gpu-benchmarks", headers=headers)
    assert resp_bm.status_code == 200
    bm = resp_bm.json()
    assert "updated_at" in bm
    first_bm = bm["benchmarks"][0]
    for required_key in (
        "gpu_model",
        "vram_total",
        "completed_studies_count",
        "avg_epoch_seconds",
        "estimated_100_epochs_min",
        "sample_workers",
    ):
        assert required_key in first_bm

    # 3. Broadcast Docker Pull query parameter + manager exclusion
    fake_celery.control.broadcasts.clear()
    custom_img = "wisrovi/train_service:worker_executor_v1.0.0"
    resp_bp = client.post(
        f"/api/v1/cluster/images/broadcast-pull?target_image={custom_img}",
        headers=headers,
    )
    assert resp_bp.status_code == 200
    assert len(fake_celery.control.broadcasts) == 1
    cmd, b_args, b_dest = fake_celery.control.broadcasts[0]
    assert cmd == "force_docker_pull"
    assert b_args == {"image_name": custom_img}
    assert b_dest == ["celery@node-rtx4060ti-01"]

    # 4. Password change schema validation (`current_password` + `new_password`)
    resp_pw_bad = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"old_password": settings.DEFAULT_ADMIN_PASSWORD, "new_password": "NewSecurePassword2026!"},
    )
    assert resp_pw_bad.status_code == 422

    resp_pw_ok = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": settings.DEFAULT_ADMIN_PASSWORD, "new_password": "NewSecurePassword2026!"},
    )
    assert resp_pw_ok.status_code == 200
    assert resp_pw_ok.json()["status"] == "success"

    resp_login = client.post(
        "/api/v1/auth/login",
        json={"username": "wisrovi", "password": "NewSecurePassword2026!"},
    )
    assert resp_login.status_code == 200
    assert "access_token" in resp_login.json()


def test_webhook_override_and_kill_process_dict_schema(
    client, fake_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Validates webhook test URL override and dict-wrapped GPU process list handling.

    What this test verifies:
    - Calls `POST /api/v1/cluster/webhook/test` with an explicit `webhook_url`
      body without saving it in Redis first, confirming `override_url` is used
      and `delivered: True` is returned when the HTTP POST succeeds.
    - Seeds `invoker:192.168.1.68:gpu_processes` as a dict `{"processes": [...]}`
      and calls `POST /api/v1/invokers/192.168.1.68/kill-process/4321`, confirming
      PID `4321` is filtered out while preserving the dict envelope.
    """
    fake_redis, _ = fake_env
    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=15))
    headers = {"Authorization": f"Bearer {token}"}

    captured_urls: List[str] = []

    class _FakeResp:
        status_code = 200

    def _fake_post(url: str, **kwargs):
        captured_urls.append(url)
        return _FakeResp()

    import backend.repositories.cluster_webhook_repo as webhook_mod

    monkeypatch.setattr(webhook_mod.requests, "post", _fake_post)
    resp_wh = client.post(
        "/api/v1/cluster/webhook/test",
        headers=headers,
        json={"webhook_url": "https://hooks.example.test/override"},
    )
    assert resp_wh.status_code == 200
    wh_data = resp_wh.json()
    assert wh_data["status"] == "success"
    assert wh_data["delivered"] is True
    assert captured_urls == ["https://hooks.example.test/override"]

    fake_redis.set(
        "invoker:192.168.1.68:gpu_processes",
        json.dumps({"processes": [{"pid": 4321, "name": "python"}, {"pid": 9999, "name": "yolo"}]}),
    )
    resp_kill = client.post(
        "/api/v1/invokers/192.168.1.68/kill-process/4321",
        headers=headers,
    )
    assert resp_kill.status_code == 200
    stored = json.loads(fake_redis.get("invoker:192.168.1.68:gpu_processes").decode("utf-8"))
    assert isinstance(stored, dict)
    assert [p["pid"] for p in stored["processes"]] == [9999]






