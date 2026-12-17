"""Study, task dispatch, diagnostics, and queue management DTO models."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class TaskResponse(BaseModel):
    """Detailed metadata and progress response for an execution task."""

    study_id: str
    study_name: Optional[str] = None
    author: Optional[str] = None
    status: str
    model: str
    task_type: str
    invoker: str
    destination_node: Optional[str] = None
    worker_ip: Optional[str] = None
    dataset: Optional[str] = None
    epoch_progress: Optional[str] = ""
    eta: Optional[Any] = None
    progress: Dict[str, Any]
    active_trial: Optional[Dict[str, Any]]
    start_time: Optional[str]
    error: Optional[Dict[str, Any]]
    k8s_pod_name: Optional[str] = None
    k8s_pod_phase: Optional[str] = None
    dozzle_url: Optional[str] = None

class QuickLaunchRequest(BaseModel):
    """Payload to trigger an immediate verification or training study run."""

    study_name: Optional[str] = Field(None, description="Study / project name")
    worker_ip: Optional[str] = Field(None, description="Target invoker IP; if empty, routed to public queue")
    task: Optional[str] = Field(None, description="Computer vision task: detect, segment, classify, etc.")
    model: str = Field("yolo26m.pt", description="YOLO base model or custom checkpoint")
    dataset: str = Field("/examples/Deteksi_komponen_elektronik.v1i/data.yaml", description="Dataset path")
    epochs: int = Field(1, ge=1, le=1000, description="Verification or training epochs")
    imgsz: Optional[int] = Field(None, description="Image resolution")
    batch_size: Optional[int] = Field(None, description="Batch size (-1 for auto, or integer)")
    priority: str = Field("NORMAL", description="Task priority: URGENT, NORMAL, or BATCH")
    start_not_before: Optional[str] = Field(None, description="Schedule execution start not before HH:MM")

class DrainRequest(BaseModel):
    """Request payload to drain an invoker node and evict running tasks."""

    reason: Optional[str] = Field("Maintenance", description="Reason for draining node")
    evict: bool = Field(True, description="Whether to evict/terminate active tasks running on this node")

class TaskDiagnosticsResponse(BaseModel):
    """Root cause failure analysis and suggested repair steps for a task."""

    study_id: str
    status: str
    error: Optional[str] = None
    root_cause: Optional[str] = None
    suggested_action: Optional[str] = None
    timestamp: Optional[str] = None

class TaskLogsResponse(BaseModel):
    """Raw container or pod execution log stream snippet for a study."""

    study_id: str
    worker_ip: Optional[str] = None
    source: Optional[str] = "container"
    logs: List[Any] = Field(default_factory=list)
    total_lines: int = 0

class QueuedTaskInfo(BaseModel):
    """Metadata for a pending task waiting inside a Celery broker queue."""

    task_id: str
    study_id: Optional[str] = None
    study_name: Optional[str] = None
    author: Optional[str] = None
    model: Optional[str] = None
    dataset: Optional[str] = None
    task_type: Optional[str] = None
    epochs: Optional[Any] = None
    batch_size: Optional[Any] = None
    imgsz: Optional[Any] = None
    fitness: Optional[str] = None
    n_trials: Optional[int] = None
    priority: str = "low"
    queue_name: str
    queued_at: Optional[str] = None

class QueueStatusResponse(BaseModel):
    """Global and per-node backlog summary across all Celery dispatch queues."""

    queues: Dict[str, int]
    total_queued: int
    tasks: List[QueuedTaskInfo]
    global_queues: Dict[str, int] = Field(default_factory=dict)
    node_queues: Dict[str, int] = Field(default_factory=dict)
    author_breakdown: Dict[str, int] = Field(default_factory=dict)
    backlog_eta_minutes: float = 0.0
    jam_alert: bool = False
    jam_reason: Optional[str] = None

class PromoteTaskRequest(BaseModel):
    """Request payload to elevate priority queue assignment of a queued task."""

    target_queue: str = Field("gpus_high", description="Target priority queue")

class ReassignTaskRequest(BaseModel):
    """Request payload to redirect a task to a different Celery dispatch queue."""

    target_queue: str = Field("wyolo_gpu_queue", description="Target queue name")

class BatchDeleteQueuedTasksRequest(BaseModel):
    """Request payload to purge a specific set of tasks from Celery queues."""

    task_ids: List[str] = Field(..., description="List of task IDs to remove from Celery queues")

class BatchDeleteQueuedTasksResponse(BaseModel):
    """Results summary of batch queue purge operation."""

    status: str
    deleted_count: int
    deleted_tasks: List[str] = Field(default_factory=list)
    remaining_count: int = 0
