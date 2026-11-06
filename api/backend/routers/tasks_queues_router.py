"""Celery broker queues, sweeps, and DLQ quarantine management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from dto import (
    BatchDeleteQueuedTasksRequest,
    BatchDeleteQueuedTasksResponse,
    PromoteTaskRequest,
    QuarantineActionResponse,
    QuarantineListResponse,
    QueueStatusResponse,
    ReassignTaskRequest,
    SweepActionResponse,
    SweepsListResponse,
)

router = APIRouter()

@router.get("/queues", response_model=QueueStatusResponse)
async def get_celery_queues(current_user: str = Depends(get_current_user)):
    """Inspects pending tasks across all Celery dispatch queues.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.get_celery_queues()

@router.post("/queues/{task_id}/promote")
async def promote_celery_task(
    task_id: str,
    payload: PromoteTaskRequest = PromoteTaskRequest(),
    current_user: str = Depends(get_current_user),
):
    """Promotes a queued task to high priority.

    Args:
        task_id: Contextual parameter or current authenticated user.
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    res = repo.promote_celery_task(task_id, target_queue=payload.target_queue, user=current_user)
    if res.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=res.get("message", "Task not found in queues"),
        )
    return res

@router.delete("/queues/{task_id}")
async def delete_celery_task(task_id: str, current_user: str = Depends(get_current_user)):
    """Cancels and removes a pending task from Celery queues before execution.

    Args:
        task_id: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    res = repo.delete_celery_task(task_id, user=current_user)
    if res.get("status") == "error":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=res.get("message", "Task not found in queues"),
        )
    return res

@router.post("/queues/batch-delete", response_model=BatchDeleteQueuedTasksResponse)
async def batch_delete_celery_tasks(
    payload: BatchDeleteQueuedTasksRequest,
    current_user: str = Depends(get_current_user),
):
    """Cancels and removes multiple pending tasks from Celery queues.

    Args:
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.delete_celery_tasks_batch(payload.task_ids, user=current_user)

@router.post("/queues/{task_id}/reassign")
async def reassign_celery_task(
    task_id: str,
    payload: ReassignTaskRequest = ReassignTaskRequest(),
    current_user: str = Depends(get_current_user),
):
    """Reassigns a queued task from any queue to a target queue.

    Args:
        task_id: Contextual parameter or current authenticated user.
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    res = repo.reassign_celery_task(task_id, target_queue=payload.target_queue, user=current_user)
    if res.get("status") == "not_found":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=res.get("message", "Task not found in queues"),
        )
    return res

@router.get("/sweeps", response_model=SweepsListResponse)
async def get_optuna_sweeps(current_user: str = Depends(get_current_user)):
    """Retrieves all aggregated Optuna sweeps, trials, and convergence metrics.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.list_optuna_sweeps()

@router.post("/sweeps/{sweep_name}/cancel", response_model=SweepActionResponse)
async def cancel_optuna_sweep(
    sweep_name: str,
    current_user: str = Depends(get_current_user),
):
    """Cancels all active trials running under a specific Optuna sweep.

    Args:
        sweep_name: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.cancel_optuna_sweep(sweep_name, user=current_user)

@router.get("/quarantine", response_model=QuarantineListResponse)
async def get_quarantined_tasks(current_user: str = Depends(get_current_user)):
    """Retrieves tasks isolated in the Dead Letter Queue (DLQ).

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.list_quarantined_tasks()

@router.post("/quarantine/{task_id}/retry", response_model=QuarantineActionResponse)
async def retry_quarantined_task(
    task_id: str,
    current_user: str = Depends(get_current_user),
):
    """Releases a quarantined task from DLQ and reschedules it for execution.

    Args:
        task_id: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.retry_quarantined_task(task_id, user=current_user)

@router.delete("/quarantine/{task_id}", response_model=QuarantineActionResponse)
async def purge_quarantined_task(
    task_id: str,
    current_user: str = Depends(get_current_user),
):
    """Permanently purges a poisoned task from the Dead Letter Queue.

    Args:
        task_id: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    repo = ClusterRepository()
    return repo.purge_quarantined_task(task_id, user=current_user)
