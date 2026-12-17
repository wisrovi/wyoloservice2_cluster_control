"""Invoker node hardware, limits, and diagnostics DTO models."""

from typing import List, Optional
from pydantic import BaseModel, Field

class InvokerLimitsUpdate(BaseModel):
    """Payload to adjust execution resource bounds for an invoker node."""

    max_gpu_percent: Optional[float] = Field(None, ge=5.0, le=100.0, description="Max GPU/VRAM % (5-100)")
    max_ram: Optional[str] = Field(None, description="Max RAM allocation string (e.g. 16g, 24g)")
    max_cpu_cores: Optional[float] = Field(None, ge=1.0, le=128.0, description="Max CPU cores allocated to executor")
    shm_size_gb: Optional[float] = Field(None, ge=1.0, le=128.0, description="K8s /dev/shm emptyDir memory limit in GiB")

class InvokerPauseRequest(BaseModel):
    """Request payload to temporarily or perpetually pause or resume an invoker."""

    action: str = Field("pause", pattern="^(pause|resume)$", description="'pause' or 'resume'")
    mode: str = Field("temporal", pattern="^(temporal|perpetual|until)$", description="'temporal', 'perpetual', or 'until'")
    hours: Optional[float] = Field(4.0, ge=0.5, le=168.0, description="Hours for temporal pause")
    until_time: Optional[str] = Field(None, pattern=r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$", description="Optional HH:MM time to wake up")

class BatchLimitsUpdate(BaseModel):
    """Batch resource bounds adjustment across multiple worker nodes."""

    max_gpu_percent: Optional[float] = Field(None, ge=5.0, le=100.0)
    max_ram: Optional[str] = None
    max_cpu_cores: Optional[float] = None
    shm_size_gb: Optional[float] = Field(None, ge=1.0, le=128.0)
    worker_ips: Optional[List[str]] = Field(None, description="Optional target IPs; if empty, applies to all online")

class PhysicalSpecs(BaseModel):
    """Hardware inventory and real-time telemetry specs of an invoker host."""

    gpu_model: str
    gpu_count: int
    gpu_memory_total: str
    ram_total: str
    cpu_cores: str
    gpu_temp_c: Optional[float] = None
    gpu_power_watts: Optional[float] = None
    gpu_tdp_watts: Optional[float] = None
    gpu_compute_util_pct: Optional[float] = None

class LimitSpecs(BaseModel):
    """Active resource limitation boundaries enforced on an invoker."""

    max_gpu_percent: float
    max_ram: str
    max_cpu_cores: float
    shm_size_gb: Optional[float] = 8.0

class K8sNodeConditions(BaseModel):
    """Kubernetes node readiness and pressure condition booleans."""

    ready: bool = True
    disk_pressure: bool = False
    memory_pressure: bool = False
    pid_pressure: bool = False
    network_unavailable: bool = False

class K8sGpuPluginStatus(BaseModel):
    """NVIDIA K8s device plugin operational status and allocation counters."""

    capacity: int = 1
    allocatable: int = 1
    allocated: int = 0
    status: str = "healthy"

class InvokerDetailResponse(BaseModel):
    """Full operational and hardware profile response for an invoker node."""

    worker_ip: str
    hostname: str
    status: str
    pause_state: str
    pause_until: str
    orchestration_runtime: Optional[str] = "Docker Standalone"
    physical: PhysicalSpecs
    limits: LimitSpecs
    k8s_conditions: Optional[K8sNodeConditions] = None
    k8s_gpu_plugin: Optional[K8sGpuPluginStatus] = None
    last_seen: str
    updated_at: str

class NodeDiagnosticResponse(BaseModel):
    """Network, service, and latency diagnostics response for a worker node."""

    worker_ip: str
    hostname: str
    status: str
    ping_ok: bool
    ssh_port_open: bool
    celery_active: bool
    latency_ms: Optional[float]
    diagnostic_summary: str
    suggested_actions: List[str]
