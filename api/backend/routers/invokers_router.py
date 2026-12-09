"""Invoker nodes management endpoints."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from backend.routers.invokers_ops_router import router as ops_router
from dto import BatchLimitsUpdate, InvokerLimitsUpdate

router = APIRouter(prefix="/api/v1/invokers", tags=["Invokers"])
router.include_router(ops_router)


def _validate_physical_caps(
    worker_ip: str,
    physical: Dict[str, Any],
    max_cpu_cores: Optional[float],
    max_ram: Optional[str],
) -> None:
    """Validates that requested CPU and RAM caps do not exceed physical host capacity.

    Args:
        worker_ip: Target invoker IP address.
        physical: Node physical hardware dictionary.
        max_cpu_cores: Optional requested CPU cores limit.
        max_ram: Optional requested RAM limit string (e.g. '16g').

    Raises:
        HTTPException: HTTP 400 if requested CPU or RAM exceeds physical host capacity.
    """
    if max_cpu_cores is not None:
        try:
            phys_cores = float(physical.get("cpu_cores") or physical.get("system_cpu_cores") or 16)
            if phys_cores > 0 and max_cpu_cores > phys_cores:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invoker {worker_ip}: requested {max_cpu_cores} CPU cores exceeds physical capacity of {int(phys_cores)}.",
                )
        except HTTPException:
            raise
        except (ValueError, TypeError):
            pass

    if max_ram is not None:
        try:
            raw_ram = physical.get("system_ram_total") or physical.get("ram_total") or "32.0 GB"
            phys_ram_str = str(raw_ram).lower().replace("gb", "").replace("gi", "").replace("g", "").replace("b", "").strip()
            req_ram_str = str(max_ram).lower().replace("gb", "").replace("gi", "").replace("g", "").replace("b", "").strip()
            if phys_ram_str and req_ram_str:
                phys_ram_gb = float(phys_ram_str)
                req_ram_gb = float(req_ram_str)
                if phys_ram_gb > 0 and req_ram_gb > phys_ram_gb:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invoker {worker_ip}: requested {max_ram} RAM exceeds physical capacity of {raw_ram}.",
                    )
        except HTTPException:
            raise
        except (ValueError, TypeError):
            pass


@router.get("", response_model=List[Dict[str, Any]])
async def list_invokers(current_user: str = Depends(get_current_user)):
    """Lists all invoker nodes with physical telemetry and dynamic limits.

    Args:
        current_user: Current authenticated user.

    Returns:
        List[Dict[str, Any]]: All registered invoker profiles.
    """
    repo = ClusterRepository()
    return repo.list_invokers()


@router.get("/{worker_ip}")
async def get_invoker_detail(worker_ip: str, current_user: str = Depends(get_current_user)):
    """Returns detailed information for a single invoker node.

    Args:
        worker_ip: Target invoker IP address.
        current_user: Current authenticated user.

    Returns:
        Dict[str, Any]: Single invoker profile.
    """
    repo = ClusterRepository()
    data = repo.get_invoker(worker_ip)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoker {worker_ip} not found",
        )
    return data


@router.put("/{worker_ip}/limits")
async def update_limits(
    worker_ip: str,
    payload: InvokerLimitsUpdate,
    current_user: str = Depends(get_current_user),
):
    """Updates dynamic resource limits (MAX_GPU %, RAM, CPU cores) for an invoker node.

    Args:
        worker_ip: Target invoker IP address.
        payload: Resource limits update payload.
        current_user: Current authenticated user.

    Returns:
        Dict[str, Any]: Operation confirmation and updated invoker profile.
    """
    repo = ClusterRepository()
    existing = repo.get_invoker(worker_ip)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Invoker {worker_ip} not found",
        )

    _validate_physical_caps(
        worker_ip=worker_ip,
        physical=existing.get("physical", {}),
        max_cpu_cores=payload.max_cpu_cores,
        max_ram=payload.max_ram,
    )

    updated = repo.update_invoker_limits(
        worker_ip=worker_ip,
        max_gpu_percent=payload.max_gpu_percent,
        max_ram=payload.max_ram,
        max_cpu_cores=payload.max_cpu_cores,
        shm_size_gb=payload.shm_size_gb,
        user=current_user,
    )
    return {
        "status": "success",
        "message": f"Updated limits for invoker {worker_ip}",
        "data": updated,
    }


@router.post("/batch-limits")
async def batch_update_limits(
    payload: BatchLimitsUpdate,
    current_user: str = Depends(get_current_user),
):
    """Updates dynamic limits across multiple or all invokers after physical cap validation.

    Args:
        payload: Batch resource limits update payload.
        current_user: Current authenticated user.

    Returns:
        Dict[str, Any]: Batch update status and affected worker IPs.
    """
    repo = ClusterRepository()
    all_invokers = repo.list_invokers()
    invoker_map = {inv["worker_ip"]: inv for inv in all_invokers if inv.get("worker_ip")}
    target_ips = payload.worker_ips or list(invoker_map.keys())

    for ip in target_ips:
        node = invoker_map.get(ip) or repo.get_invoker(ip)
        if not node:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Invoker {ip} not found",
            )
        _validate_physical_caps(
            worker_ip=ip,
            physical=node.get("physical", {}),
            max_cpu_cores=payload.max_cpu_cores,
            max_ram=payload.max_ram,
        )

    updated_count = 0
    for ip in target_ips:
        repo.update_invoker_limits(
            worker_ip=ip,
            max_gpu_percent=payload.max_gpu_percent,
            max_ram=payload.max_ram,
            max_cpu_cores=payload.max_cpu_cores,
            shm_size_gb=payload.shm_size_gb,
            user=current_user,
        )
        updated_count += 1

    return {
        "status": "success",
        "message": f"Successfully updated limits on {updated_count} invoker nodes",
        "target_ips": target_ips,
    }
