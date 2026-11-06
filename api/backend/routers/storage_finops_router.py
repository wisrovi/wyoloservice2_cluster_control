"""Storage, FinOps, Green AI, watchdog, and security audit endpoints."""

from fastapi import APIRouter, Depends, Query

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from dto import (
    AuditLogResponse,
    ClusterCapabilitiesResponse,
    ClusterStorageResponse,
    ElectricityRateUpdate,
    FinOpsReportResponse,
    GreenAiMetricsResponse,
    K8sPurgeResponse,
    WatchdogAlertResponse,
)

router = APIRouter()

@router.get("/storage")
@router.get("/storage/inspect")
async def get_storage_admin(current_user: str = Depends(get_current_user)):
    """Inspects Samba CIFS and MinIO S3 storage health and capacity.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_storage()

@router.get("/finops")
async def get_finops_report(current_user: str = Depends(get_current_user)):
    """Calculates cumulative electrical energy cost across all cluster GPUs.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_finops_report()

@router.put("/finops/rate")
@router.post("/finops/rate")
async def update_electricity_rate(
    payload: ElectricityRateUpdate,
    current_user: str = Depends(get_current_user),
):
    """Updates baseline electricity utility tariff in EUR per kWh.

    Args:
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.set_electricity_rate(rate_eur_per_kwh=payload.rate_eur_per_kwh, user=current_user)

@router.get("/green-ai")
async def get_green_ai_metrics(current_user: str = Depends(get_current_user)):
    """Computes carbon emission footprints and environmental offset metrics.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_green_ai_metrics()

@router.get("/watchdog")
async def get_watchdog_status(current_user: str = Depends(get_current_user)):
    """Runs automated watchdog diagnostic and detects silent cluster stalls.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.run_watchdog_check()

@router.post("/watchdog/check-and-alert")
async def check_and_alert_watchdog(current_user: str = Depends(get_current_user)):
    """Runs proactive health check and fires webhook notifications if critical alerts detected.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.check_and_trigger_watchdog_alerts()

@router.get("/audit-logs")
@router.get("/audit/logs")
async def get_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    current_user: str = Depends(get_current_user),
):
    """Retrieves immutable security and operator action history.

    Args:
        limit: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    logs = repo.get_admin_audit_logs(limit=limit)
    return {"logs": logs, "total_events": len(logs)}

@router.get("/capabilities")
async def get_cluster_capabilities(current_user: str = Depends(get_current_user)):
    """Exposes supported research capabilities and feature flag toggles.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_cluster_capabilities()

@router.post("/k8s/purge-pods")
@router.post("/k8s/purge-stale-pods")
async def purge_stale_k8s_pods(current_user: str = Depends(get_current_user)):
    """Evicts completed, failed, or evicted pods from the k8s cluster.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.purge_stale_k8s_pods(user=current_user)

@router.post("/smoke-test")
async def run_cluster_smoke_test(current_user: str = Depends(get_current_user)):
    """Executes an end-to-end smoke test across Redis and online workers.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.run_cluster_smoke_test(user=current_user)
