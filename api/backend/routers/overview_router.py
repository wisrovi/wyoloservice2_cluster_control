"""Cluster overview endpoints."""

import asyncio
import inspect
import json
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
import jwt

from backend.auth import get_current_user
from backend.config import settings
from backend.redis_client import ClusterRepository
from backend.routers.governance_router import router as governance_router
from backend.routers.storage_finops_router import router as storage_finops_router
from dto import (
    ClusterHealthResponse,
    ClusterOverviewResponse,
    GpuLeaderboardResponse,
    HousekeepingPreviewResponse,
    HousekeepingPurgeResponse,
    SmartDispatchRecommendation,
    WebhookConfigRequest,
    WorkloadTrendsResponse,
)

router = APIRouter(prefix="/api/v1/cluster", tags=["Cluster"])
router.include_router(storage_finops_router)
router.include_router(governance_router)

@router.get("/overview")
def get_overview(current_user: str = Depends(get_current_user)):
    """Calculates cluster-wide metrics (nodes, GPUs, active trials, pause states).

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_overview()

@router.get("/health")
def get_cluster_health(current_user: str = Depends(get_current_user)):
    """Returns real-time health watchdog status: Redis latency, zombie nodes, and healthy count.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_health()

@router.get("/webhook")
def get_webhook_config(current_user: str = Depends(get_current_user)):
    """Returns the current webhook configuration.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_webhook_config()

@router.post("/webhook")
def save_webhook_config(
    payload: WebhookConfigRequest,
    current_user: str = Depends(get_current_user),
):
    """Saves webhook notification settings in Redis.

    Args:
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.set_webhook_config(webhook_url=payload.webhook_url, enabled=payload.enabled)

@router.post("/webhook/test")
def test_webhook_notification(
    payload: Optional[Dict[str, Any]] = Body(default=None),
    current_user: str = Depends(get_current_user),
):
    """Dispatches a test notification to the configured or provided webhook.

    Args:
        payload: Optional body with `webhook_url` override.
        current_user: Current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    override_url = payload.get("webhook_url") if isinstance(payload, dict) else None
    success = repo.send_webhook_notification(
        title="Cluster Notification Test",
        message=f"Test notification successfully sent by operator {current_user}.",
        level="info",
        override_url=override_url,
    )
    return {
        "status": "success" if success else "failed",
        "delivered": success,
        "message": "Notification sent" if success else "Failed to send notification or webhook is disabled",
    }

@router.get("/estimate-duration")
def estimate_duration(
    model: str = Query("yolov8n-cls.pt"),
    epochs: int = Query(1, ge=1, le=1000),
    dataset: str = Query("/examples/"),
    current_user: str = Depends(get_current_user),
):
    """Estimates training duration based on model complexity and epoch count.

    Args:
        model: Contextual parameter or current authenticated user.
        epochs: Contextual parameter or current authenticated user.
        dataset: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.estimate_training_duration(model=model, epochs=epochs, dataset=dataset)

@router.get("/recommend-node")
def recommend_node(
    model: str = Query("yolov8n-cls.pt"),
    current_user: str = Depends(get_current_user),
):
    """Smart dispatcher: recommends optimal invoker node based on workload and GPU fitness.

    Args:
        model: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.recommend_smart_dispatch(model=model)

@router.get("/benchmarks")
@router.get("/gpu-benchmarks")
def get_gpu_benchmarks(current_user: str = Depends(get_current_user)):
    """Retrieves empirical GPU throughput and training speed benchmark leaderboard.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_gpu_benchmarks()

@router.get("/housekeeping/preview")
def get_housekeeping_preview(current_user: str = Depends(get_current_user)):
    """Returns reclaimable storage analysis for dead and stale failed studies.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_housekeeping_preview()

@router.post("/housekeeping/purge")
def purge_housekeeping(current_user: str = Depends(get_current_user)):
    """Purges orphaned state records and stale failed studies from Redis.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.purge_housekeeping_studies()

@router.get("/trends")
def get_workload_trends(current_user: str = Depends(get_current_user)):
    """Analyzes historical submission traffic to identify peak operational hours.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_workload_trends()


@router.get("/topology")
async def get_cluster_topology(current_user: str = Depends(get_current_user)):
    """Returns a structured topology graph of Control Plane, Redis, Invokers, and Active Executors.

    Args:
        current_user: Current authenticated operator.

    Returns:
        dict: Nodes and edges describing live cluster topology.
    """
    repo = ClusterRepository()
    invokers, health = await asyncio.gather(
        asyncio.to_thread(repo.list_invokers),
        asyncio.to_thread(repo.get_cluster_health),
    )

    storage_ok = (
        (health.get("storage_minio") or {}).get("status") == "healthy"
        or (health.get("storage_samba") or {}).get("status") == "healthy"
    )
    nodes = [
        {"id": "manager", "label": "Manager / Control", "type": "control", "status": "online"},
        {
            "id": "redis",
            "label": f"Redis Broker ({health.get('redis_latency_ms', 0)}ms)",
            "type": "broker",
            "status": "online" if health.get("redis_status", "healthy") == "healthy" else "offline",
        },
        {"id": "storage", "label": "MinIO S3 & CIFS", "type": "storage", "status": "online" if storage_ok else "offline"},
    ]
    edges = [
        {"from": "manager", "to": "redis", "label": "Celery AMQP/Redis"},
        {"from": "manager", "to": "storage", "label": "Artifacts & Datasets"},
    ]

    for inv in invokers:
        ip = inv.get("ip") or inv.get("worker_ip") or "unknown"
        hostname = inv.get("hostname") or ip
        pause_state = inv.get("pause_state") or ""
        state = inv.get("status", "online")
        if inv.get("draining") or pause_state == "draining":
            state = "draining"
        elif inv.get("paused") or "pause" in pause_state:
            state = "paused"
        physical = inv.get("physical") or {}
        node_id = f"inv:{ip}"
        nodes.append({
            "id": node_id,
            "label": hostname,
            "ip": ip,
            "gpu": physical.get("gpu_model") or inv.get("gpu_model") or inv.get("gpu_name") or "GPU",
            "vram_pct": physical.get("gpu_compute_util_pct") if physical.get("gpu_compute_util_pct") is not None else inv.get("gpu_utilization", 0),
            "temp_c": physical.get("gpu_temp_c") if physical.get("gpu_temp_c") is not None else inv.get("gpu_temp", 0),
            "type": "invoker",
            "status": state,
        })
        edges.append({"from": "redis", "to": node_id, "label": "Tasks"})

    return {
        "nodes": nodes,
        "edges": edges,
        "summary": {
            "total_invokers": len(invokers),
            "online_invokers": sum(1 for n in nodes if n["type"] == "invoker" and n["status"] == "online"),
            "redis_latency_ms": health.get("redis_latency_ms", 0),
        },
    }


@router.get("/stream")
async def stream_cluster_telemetry(
    token: str = Query(..., description="JWT access token for EventSource SSE authentication"),
    once: bool = Query(False, description="Emit a single snapshot and close (useful for testing)"),
):
    """Streams real-time cluster overview and health snapshots over Server-Sent Events (SSE).

    Args:
        token: Bearer JWT passed via query string because browser EventSource lacks custom headers.
        once: When True, yields one telemetry frame and terminates cleanly.

    Returns:
        StreamingResponse: text/event-stream feed of cluster state.
    """
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        if not payload.get("sub"):
            raise ValueError("Missing subject")
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired SSE token",
        )

    async def event_generator():
        repo = ClusterRepository()
        try:
            while True:
                invokers = await asyncio.to_thread(repo.list_invokers)
                if "invokers" in inspect.signature(repo.get_cluster_health).parameters:
                    health = await asyncio.to_thread(repo.get_cluster_health, invokers=invokers)
                else:
                    health = await asyncio.to_thread(repo.get_cluster_health)
                overview = {
                    "total_nodes": len(invokers),
                    "total_invokers": len(invokers),
                    "total_gpus": sum((i.get("physical") or {}).get("gpu_count", 1) for i in invokers),
                    "online_nodes": sum(1 for i in invokers if i.get("status") == "online"),
                }
                snapshot = {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "overview": overview,
                    "health": health,
                }
                yield f"event: telemetry\ndata: {json.dumps(snapshot, default=str)}\n\n"
                if once:
                    break
                await asyncio.sleep(10)
        except asyncio.CancelledError:
            return

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
