"""Cluster overview endpoints."""

from fastapi import APIRouter, Depends, Query

from backend.auth import get_current_user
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
async def get_overview(current_user: str = Depends(get_current_user)):
    """Calculates cluster-wide metrics (nodes, GPUs, active trials, pause states).

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_overview()

@router.get("/health")
async def get_cluster_health(current_user: str = Depends(get_current_user)):
    """Returns real-time health watchdog status: Redis latency, zombie nodes, and healthy count.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_health()

@router.get("/webhook")
async def get_webhook_config(current_user: str = Depends(get_current_user)):
    """Returns the current webhook configuration.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_webhook_config()

@router.post("/webhook")
async def save_webhook_config(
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
async def test_webhook_notification(current_user: str = Depends(get_current_user)):
    """Dispatches a test notification to the configured webhook.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    success = repo.send_webhook_notification(
        title="Cluster Notification Test",
        message=f"Test notification successfully sent by operator {current_user}.",
        level="info",
    )
    return {
        "status": "success" if success else "failed",
        "message": "Notification sent" if success else "Failed to send notification or webhook is disabled",
    }

@router.get("/estimate-duration")
async def estimate_duration(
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
async def recommend_node(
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
async def get_gpu_benchmarks(current_user: str = Depends(get_current_user)):
    """Retrieves empirical GPU throughput and training speed benchmark leaderboard.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_gpu_benchmarks()

@router.get("/housekeeping/preview")
async def get_housekeeping_preview(current_user: str = Depends(get_current_user)):
    """Returns reclaimable storage analysis for dead and stale failed studies.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_housekeeping_preview()

@router.post("/housekeeping/purge")
async def purge_housekeeping(current_user: str = Depends(get_current_user)):
    """Purges orphaned state records and stale failed studies from Redis.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.purge_housekeeping_studies()

@router.get("/trends")
async def get_workload_trends(current_user: str = Depends(get_current_user)):
    """Analyzes historical submission traffic to identify peak operational hours.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_workload_trends()
