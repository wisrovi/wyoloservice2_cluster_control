"""Cluster health, overview, benchmarks, and Green AI metrics DTO models."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

class WebhookConfigRequest(BaseModel):
    """Configuration payload for external alerts webhook notifications."""

    webhook_url: str = Field(..., description="Webhook endpoint URL (Discord, Telegram, Slack, generic)")
    enabled: bool = Field(True, description="Whether notifications are enabled")

class ClusterHealthResponse(BaseModel):
    """Global cluster connectivity, storage, and node heartbeat status."""

    status: Optional[str] = "healthy"
    redis_status: str
    redis_latency_ms: float
    total_nodes: int
    healthy_nodes: int
    zombie_nodes: Any = 0
    paused_nodes: Optional[int] = 0
    storage_samba: Any = "healthy"
    storage_minio: Any = "healthy"
    celery_broker_status: Optional[str] = "healthy"
    active_tasks_count: Optional[int] = 0
    last_checked: Optional[str] = None
    timestamp: Optional[str] = None

class ClusterOverviewResponse(BaseModel):
    """Aggregate cluster hardware metrics, online capacity, and node list."""

    total_nodes: int
    online_nodes: Optional[int] = 0
    active_nodes: int
    paused_nodes: int
    total_gpus: int
    active_trials: Optional[int] = 0
    active_trials_count: Optional[int] = 0
    invokers: List[Dict[str, Any]] = []
    timestamp: Optional[str] = None

class SmartDispatchRecommendation(BaseModel):
    """Intelligent placement recommendation for routing a specific model."""

    target_ip: str
    hostname: str
    gpu_model: str
    vram_total: str
    score: float
    reason: str

class GpuBenchmarkItem(BaseModel):
    """Historical benchmark telemetry record for a GPU hardware family."""

    gpu_model: str
    completed_studies_count: int
    avg_throughput_img_s: float
    avg_epoch_seconds: float
    estimated_100_epochs_min: float
    sample_workers: List[str]

class GpuLeaderboardResponse(BaseModel):
    """Aggregated training speed leaderboard across cluster GPU models."""

    benchmarks: List[GpuBenchmarkItem]
    updated_at: str

class HousekeepingPreviewResponse(BaseModel):
    """Preview of reclaimable storage and stale failed studies in Redis."""

    stale_failed_studies_count: int
    stale_study_ids: List[str]
    redis_memory_human: str
    estimated_reclaimed_kb: Optional[int] = 0
    estimated_reclaimable_bytes: Optional[int] = 0

class HousekeepingPurgeResponse(BaseModel):
    """Results status of automated Redis housekeeping cleanup operation."""

    purged_studies_count: int
    status: str
    message: str

class WorkloadTrendsResponse(BaseModel):
    """Temporal study submission distribution across hours and weekdays."""

    hourly_distribution: Dict[str, int]
    daily_distribution: Dict[str, int]
    busiest_hour: str
    total_analyzed: int

class GreenAiMetricsResponse(BaseModel):
    """Cluster sustainability, carbon footprint, and energy consumption metrics."""

    total_training_hours: Optional[float] = 0.0
    estimated_kwh: float = 0.0
    estimated_co2_kg: float = 0.0
    trees_offset_equivalent: Optional[float] = 0.0
    trees_offset_needed: Optional[float] = 0.0
    clean_energy_percentage: Optional[float] = 0.0
    cluster_carbon_intensity: Optional[str] = "Normal"
    avg_efficiency_img_per_watt: Optional[float] = 0.0
    gpu_breakdown: List[Dict[str, Any]] = []
    calculation_basis: Optional[str] = "Hardware TDP"
    last_calculated: Optional[str] = None

class StudyCompareRequest(BaseModel):
    """Payload specifying studies to cross-analyze metrics and hyperparams."""

    study_ids: List[str] = Field(..., min_length=2, max_length=5, description="List of study IDs (2 to 5)")

class StudyCompareResponse(BaseModel):
    """Side-by-side comparative analysis of multiple completed studies."""

    studies: List[Dict[str, Any]]
    common_model: Optional[str] = None
    best_study_id: Optional[str] = None
    comparison_summary: str
    timestamp: Optional[str] = None

class WatchdogAlertResponse(BaseModel):
    """Real-time cluster anomaly detection output from automated watchdog."""

    status: str
    alerts_detected: List[str]
    webhook_sent: Optional[bool] = False
    details: Optional[Dict[str, Any]] = None
    timestamp: str

class ReproducibilityResponse(BaseModel):
    """Deterministic reproduction recipe and fingerprint for a study."""

    study_id: str
    docker_run_command: str
    training_yaml: str
    sha256_fingerprint: str
    generated_at: str

ReproducibilityManifestResponse = ReproducibilityResponse
