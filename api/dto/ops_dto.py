"""Cluster image sync, datasets, dead-letter quarantine, and scheduler DTO models."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class NodeImageStatus(BaseModel):
    """Docker image synchronization status on an invoker host."""

    worker_ip: str
    hostname: str
    image_tag: str
    image_digest: Optional[str] = None
    status: str
    last_checked: str

class ClusterImagesResponse(BaseModel):
    """Synchronized Docker container image distribution across workers."""

    target_image: str
    latest_tag: str
    synchronized_nodes: int
    total_nodes: int
    nodes: List[NodeImageStatus]

class BroadcastPullResponse(BaseModel):
    """Summary of distributed Docker image pull broadcast across nodes."""

    target_image: str
    status: str
    dispatched_nodes: List[str]
    excluded_nodes: List[str]
    message: str

class DatasetValidationRequest(BaseModel):
    """Payload to request validation of a dataset structure on storage."""

    dataset_path: str = Field(..., description="Dataset path on host or network")

class DatasetInspectionResponse(BaseModel):
    """Structural inspection results of a YOLO dataset directory."""

    dataset_path: str
    valid: bool
    data_yaml_exists: bool
    train_split_exists: bool
    val_split_exists: bool
    num_classes: Optional[int] = None
    class_names: List[str] = Field(default_factory=list)
    train_images_count: int = 0
    val_images_count: int = 0
    details: str

class AvailableDatasetsResponse(BaseModel):
    """Catalog of datasets discovered on shared storage volumes."""

    base_path: str
    datasets: List[Dict[str, Any]]

class QuarantinedTask(BaseModel):
    """Record of a task placed in dead-letter quarantine."""

    task_id: str
    study_id: str
    failed_at: str
    failure_count: int
    last_error: str
    root_cause: Optional[str] = None
    worker_ip: Optional[str] = None
    original_queue: str

class QuarantineListResponse(BaseModel):
    """Active quarantined task dead-letter inventory."""

    total_quarantined: int
    tasks: List[QuarantinedTask]

class QuarantineActionResponse(BaseModel):
    """Result of retrying or discarding a quarantined task."""

    task_id: str
    action: str
    status: str
    message: str

class SchedulerPolicy(BaseModel):
    """Time-of-day resource throttling policy rules."""

    enabled: bool = False
    office_start_hour: int = Field(9, ge=0, le=23)
    office_end_hour: int = Field(18, ge=0, le=23)
    office_max_gpu_percent: float = Field(25.0, ge=5.0, le=100.0)
    night_max_gpu_percent: float = Field(90.0, ge=5.0, le=100.0)
    target_worker_ips: List[str] = Field(default_factory=list, description="Target worker IPs")
    weekend_full_throttle: bool = True

class SchedulerPolicyResponse(BaseModel):
    """Active scheduler policy profile and current server enforcement state."""

    policy: SchedulerPolicy
    current_mode: str
    server_time: str
    active_profile_description: str

class SupportBundleResponse(BaseModel):
    """Complete diagnostic snapshot of cluster state for technical support."""

    bundle_id: str
    generated_at: str
    generated_by: str
    cluster_overview: Dict[str, Any]
    invokers_snapshot: List[Dict[str, Any]]
    active_tasks: List[Dict[str, Any]]
    quarantined_tasks: List[Dict[str, Any]]
    recent_audit_events: List[Dict[str, Any]]
    system_metrics: Dict[str, Any]

class RichWebhookTestRequest(BaseModel):
    """Payload to trigger a rich webhook test event."""

    event_type: str = Field("study_completed", description="Event type")
    webhook_url: Optional[str] = None

class RichWebhookResponse(BaseModel):
    """Result of delivering a test rich webhook notification."""

    status: str
    event_type: str
    delivered: bool
    payload_preview: Dict[str, Any]
    message: str
