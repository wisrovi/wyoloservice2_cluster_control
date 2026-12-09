"""Task management and study execution router."""

from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from backend.routers.tasks_analysis_router import router as analysis_router
from backend.routers.tasks_queues_router import router as queues_router
from dto import QuickLaunchRequest

router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])
router.include_router(queues_router)
router.include_router(analysis_router)

@router.get("/active", response_model=List[Dict[str, Any]])
async def get_active_tasks(current_user: str = Depends(get_current_user)):
    """Returns all currently running training studies in the cluster.

    Args:
        current_user: Current authenticated operator username.

    Returns:
        List of active task dictionaries.
    """
    repo = ClusterRepository()
    return repo.list_active_tasks()

@router.get("/history", response_model=List[Dict[str, Any]])
async def get_task_history(
    limit: int = Query(50, ge=1, le=500),
    search: Optional[str] = Query(None),
    author: Optional[str] = Query(None),
    worker_ip: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    current_user: str = Depends(get_current_user),
):
    """Retrieves historical studies with filtering by search term, author, node, and status.

    Args:
        limit: Max studies to return.
        search: Study name keyword search.
        author: Filter by author.
        worker_ip: Filter by assigned node IP.
        status_filter: Filter by study state.
        current_user: Current authenticated user.

    Returns:
        List of historical study records.
    """
    repo = ClusterRepository()
    return repo.list_all_studies(
        limit=limit,
        search=search,
        author=author,
        worker_ip=worker_ip,
        status_filter=status_filter,
    )

@router.post("/quick-launch")
async def quick_launch_task(
    payload: QuickLaunchRequest,
    current_user: str = Depends(get_current_user),
):
    """Dispatches a training task to the Celery invoker worker queue.

    Args:
        payload: Training dispatch parameters.
        current_user: Current authenticated user.

    Returns:
        Success dispatch response payload.
    """
    repo = ClusterRepository()
    return repo.quick_launch_test(
        worker_ip=payload.worker_ip,
        model=payload.model,
        dataset=payload.dataset,
        epochs=payload.epochs,
        priority=payload.priority,
        author=current_user,
        task=payload.task,
        imgsz=payload.imgsz,
        batch_size=payload.batch_size,
        study_name=payload.study_name,
        start_not_before=payload.start_not_before,
    )

@router.post("/{study_id}/cancel")
async def cancel_study_task(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Sends abort signal to cancel a running study and mark state in Redis.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        Cancellation status dictionary.
    """
    repo = ClusterRepository()
    success = repo.cancel_study(study_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to cancel study '{study_id}': study not found or not active.",
        )
    return {
        "status": "success",
        "study_id": study_id,
        "message": f"Study {study_id} cancelled",
    }
