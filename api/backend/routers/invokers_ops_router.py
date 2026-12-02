"""Invoker node administrative operations endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from dto import (
    DrainRequest,
    InvokerPauseRequest,
    KillProcessResponse,
    NodeDiagnosticResponse,
    NodeGpuProcessesResponse,
    RemoteOperationResponse,
)

router = APIRouter()

@router.post("/{worker_ip}/pause")
async def pause_or_resume(
    worker_ip: str,
    payload: InvokerPauseRequest = InvokerPauseRequest(),
    current_user: str = Depends(get_current_user),
):
    """Pauses (temporal / perpetual / until) or resumes public task consumption on an invoker node.

    Args:
        worker_ip: Target invoker IPv4 address.
        payload: Pause or resume directive parameters.
        current_user: Authenticated administrator username.

    Returns:
        dict: Operation status and updated invoker profile.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    updated = repo.set_invoker_pause(
        worker_ip=worker_ip,
        action=payload.action,
        mode=payload.mode,
        hours=payload.hours,
        until_time=payload.until_time,
        user=current_user,
    )
    return {"status": "success", "message": f"Executed '{payload.action}' on invoker {worker_ip}", "data": updated}


@router.post("/{worker_ip}/resume")
async def resume_invoker(
    worker_ip: str,
    current_user: str = Depends(get_current_user),
):
    """Convenience endpoint resuming public queue consumption on an invoker node.

    Args:
        worker_ip: Target invoker IPv4 address.
        current_user: Authenticated administrator username.

    Returns:
        dict: Operation status and updated invoker profile.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    updated = repo.set_invoker_pause(worker_ip=worker_ip, action="resume", user=current_user)
    return {"status": "success", "message": f"Executed 'resume' on invoker {worker_ip}", "data": updated}


@router.post("/{worker_ip}/drain")
async def drain_invoker(
    worker_ip: str,
    payload: DrainRequest = DrainRequest(),
    current_user: str = Depends(get_current_user),
):
    """Puts an invoker node in graceful drain mode: halts public consumption and optionally evicts workloads.

    Args:
        worker_ip: Target invoker IPv4 address.
        payload: Drain reason and eviction preference.
        current_user: Authenticated administrator username.

    Returns:
        dict: Operation status and updated invoker profile.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    updated = repo.set_invoker_drain(
        worker_ip=worker_ip,
        reason=payload.reason or "Maintenance",
        evict=payload.evict,
        user=current_user,
    )
    return {
        "status": "success",
        "message": f"Invoker {worker_ip} is now draining (Reason: {payload.reason}, Evict: {payload.evict})",
        "data": updated,
    }

@router.get("/{worker_ip}/diagnose", response_model=NodeDiagnosticResponse)
async def diagnose_invoker_node(
    worker_ip: str,
    current_user: str = Depends(get_current_user),
):
    """Performs deep socket and Celery connectivity probe to diagnose node status.

    Args:
        worker_ip: Target invoker IPv4 address.
        current_user: Authenticated administrator username.

    Returns:
        NodeDiagnosticResponse: Diagnostic check results.
    """
    return ClusterRepository().diagnose_node(worker_ip)


@router.get("/{worker_ip}/processes", response_model=NodeGpuProcessesResponse)
async def get_node_gpu_processes(
    worker_ip: str,
    current_user: str = Depends(get_current_user),
):
    """Retrieves live GPU process allocation table and zombie process flags for a node.

    Args:
        worker_ip: Target invoker IPv4 address.
        current_user: Authenticated administrator username.

    Returns:
        NodeGpuProcessesResponse: Active GPU processes and zombie flags.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    return repo.get_node_gpu_processes(worker_ip)


@router.post("/{worker_ip}/kill-process/{pid}", response_model=KillProcessResponse)
async def kill_node_gpu_process(
    worker_ip: str,
    pid: int,
    current_user: str = Depends(get_current_user),
):
    """Kills a rogue or zombie GPU process on an invoker node via Celery control.

    Args:
        worker_ip: Target invoker IPv4 address.
        pid: Host process identifier.
        current_user: Authenticated administrator username.

    Returns:
        KillProcessResponse: Process termination outcome.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    return repo.kill_node_gpu_process(worker_ip=worker_ip, pid=pid, user=current_user)


@router.post("/{worker_ip}/restart-service", response_model=RemoteOperationResponse)
async def restart_node_service(
    worker_ip: str,
    current_user: str = Depends(get_current_user),
):
    """Sends a remote restart signal to the invoker worker service.

    Args:
        worker_ip: Target invoker IPv4 address.
        current_user: Authenticated administrator username.

    Returns:
        RemoteOperationResponse: Remote restart signal outcome.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    return repo.restart_node_service(worker_ip, user=current_user)


@router.post("/{worker_ip}/prune-docker", response_model=RemoteOperationResponse)
async def prune_node_docker(
    worker_ip: str,
    current_user: str = Depends(get_current_user),
):
    """Triggers an administrative Docker system prune on the remote invoker to free disk space.

    Args:
        worker_ip: Target invoker IPv4 address.
        current_user: Authenticated administrator username.

    Returns:
        RemoteOperationResponse: Remote Docker prune outcome.
    """
    repo = ClusterRepository()
    if not repo.get_invoker(worker_ip):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Invoker {worker_ip} not found")
    return repo.prune_node_docker(worker_ip, user=current_user)
