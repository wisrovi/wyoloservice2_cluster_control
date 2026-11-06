"""Task analysis, comparison, metrics, logs, and diagnostics sub-router."""

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Query

from backend.auth import get_current_user
from backend.redis_client import ClusterRepository
from dto import (
    K8sPodEventsResponse,
    KillPodResponse,
    ReproducibilityManifestResponse,
    StudyCompareRequest,
    StudyCompareResponse,
    TaskDiagnosticsResponse,
    TaskLogsResponse,
)

router = APIRouter()

@router.post("/compare")
async def compare_studies(
    payload: StudyCompareRequest,
    current_user: str = Depends(get_current_user),
):
    """Provides side-by-side comparison of hyperparameters and metrics for multiple studies.

    Args:
        payload: List of study IDs to compare.
        current_user: Current authenticated user.

    Returns:
        StudyCompareResponse model.
    """
    repo = ClusterRepository()
    return repo.compare_studies(study_ids=payload.study_ids)

@router.get("/{study_id}/reproducibility", response_model=ReproducibilityManifestResponse)
async def get_study_reproducibility(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Generates a standalone reproducibility manifest for a completed study.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        ReproducibilityManifestResponse model.
    """
    repo = ClusterRepository()
    return repo.get_study_reproducibility(study_id=study_id)

@router.get("/{study_id}/metrics", response_model=List[Dict[str, Any]])
async def get_study_metrics(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Returns trial metrics history for Optuna optimization visualization plots.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        List of trial metric dictionaries.
    """
    repo = ClusterRepository()
    return repo.get_study_trials_metrics(study_id=study_id)

@router.get("/{study_id}/logs")
async def get_task_logs(
    study_id: str,
    limit: int = Query(200, ge=10, le=1000),
    current_user: str = Depends(get_current_user),
):
    """Retrieves real-time stdout/stderr lines from a running or completed task container.

    Args:
        study_id: Unique study identifier.
        limit: Max lines to return.
        current_user: Current authenticated user.

    Returns:
        TaskLogsResponse model.
    """
    repo = ClusterRepository()
    lines = repo.get_task_logs(study_id=study_id, limit=limit)
    return {"study_id": study_id, "total_lines": len(lines), "logs": lines}

@router.get("/{study_id}/diagnostics", response_model=TaskDiagnosticsResponse)
async def get_task_diagnostics(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Provides root cause analysis, error trace, and suggested remedies for a failed study.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        TaskDiagnosticsResponse model.
    """
    repo = ClusterRepository()
    return repo.get_task_diagnostics(study_id=study_id)

@router.get("/{study_id}/k8s-events")
async def get_task_k8s_events(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Retrieves Kubernetes pod scheduling lifecycle events and node placement logs.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        K8sPodEventsResponse model.
    """
    repo = ClusterRepository()
    return repo.get_task_k8s_events(study_id=study_id)

@router.post("/{study_id}/kill-pod")
async def kill_task_pod(
    study_id: str,
    current_user: str = Depends(get_current_user),
):
    """Sends administrative termination signal to kill a running training Kubernetes Pod.

    Args:
        study_id: Unique study identifier.
        current_user: Current authenticated user.

    Returns:
        KillPodResponse model.
    """
    repo = ClusterRepository()
    return repo.kill_task_pod(study_id=study_id, user=current_user)
