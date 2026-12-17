"""System storage, FinOps, audit logging, and hardware operations DTO models."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class StorageVolumeInfo(BaseModel):
    """Storage volume filesystem usage, availability, and latency status."""

    name: str
    mount_path: str
    status: str
    total_gb: float
    used_gb: float
    free_gb: float
    percent_used: float
    latency_ms: Optional[float]
    permissions: str = "read/write"

class MinioBucketInfo(BaseModel):
    """MinIO S3 storage bucket statistics and health report."""

    name: str
    objects_count: int
    size_mb: float
    status: str

class ClusterStorageResponse(BaseModel):
    """Aggregated cluster storage metrics covering NFS/Samba and MinIO."""

    volumes: List[StorageVolumeInfo]
    minio_buckets: List[MinioBucketInfo]
    overall_status: str
    last_checked: str

class ElectricityRateUpdate(BaseModel):
    """Payload to configure utility electricity tariff for FinOps calculations."""

    rate_eur_per_kwh: float = Field(0.18, ge=0.01, le=2.0, description="Cost in EUR per kWh")
    currency: str = Field("EUR", description="Currency symbol")

class FinOpsReportResponse(BaseModel):
    """Financial operations and electrical utility cost expenditure report."""

    total_kwh: float
    rate_eur_per_kwh: float
    total_cost_eur: float
    currency: str
    gpu_cost_breakdown: List[Dict[str, Any]]
    projected_monthly_cost_eur: float
    timestamp: str

class AuditLogEntry(BaseModel):
    """Single administrative action record stored in cluster security ledger."""

    event_id: str
    timestamp: str
    user: str
    action: str
    target: str
    details: str
    status: str = "success"

class AuditLogResponse(BaseModel):
    """Security and compliance audit history logs response."""

    logs: List[AuditLogEntry]
    total_events: int

class ClusterCapabilityModule(BaseModel):
    """Feature gate and research capability module definition."""

    module_id: str
    name: str
    category: str
    description: str
    enabled: bool
    research_tier: str

class ClusterCapabilitiesResponse(BaseModel):
    """Ecosystem module availability and Docker container version matrix."""

    modules: List[ClusterCapabilityModule]
    docker_image: str
    total_modules: int
    active_modules: int

class GpuProcessInfo(BaseModel):
    """Information regarding a process running on host GPU hardware."""

    pid: int
    name: str
    vram_used_mb: float
    elapsed: Optional[str] = None
    is_zombie: bool = False
    zombie_reason: Optional[str] = None

class NodeGpuProcessesResponse(BaseModel):
    """Telemetry report of all active and zombie GPU processes on a node."""

    worker_ip: str
    hostname: str
    gpu_model: str
    total_vram_mb: float
    used_vram_mb: float
    free_vram_mb: float
    processes: List[GpuProcessInfo]
    has_zombies: bool = False

class KillProcessResponse(BaseModel):
    """Result of terminating a rogue or zombie GPU process on a worker."""

    status: str
    message: str
    pid: int
    worker_ip: str

class RemoteOperationResponse(BaseModel):
    """Outcome of a remote node administrative management action."""

    worker_ip: str
    operation: str
    status: str
    message: str

class SmokeTestResponse(BaseModel):
    """Summary of cluster-wide smoke test validation across online nodes."""

    status: str
    total_nodes: int
    dispatched_nodes: List[str]
    summary: str
    results: List[Dict[str, Any]]
