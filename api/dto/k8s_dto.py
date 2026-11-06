"""Kubernetes pods, events, and hyperparameter sweep DTO models."""

from typing import List, Optional
from pydantic import BaseModel, Field

class K8sPodEvent(BaseModel):
    """Event log record from Kubernetes cluster for an execution pod."""

    type: str = "Normal"
    reason: str
    message: str
    timestamp: str
    count: int = 1

class K8sPodEventsResponse(BaseModel):
    """Lifecycle event trace stream for a specific study pod."""

    study_id: str
    pod_name: Optional[str] = None
    worker_ip: Optional[str] = None
    phase: str
    events: List[K8sPodEvent]
    total_events: int

class KillPodResponse(BaseModel):
    """Status report from terminating a Kubernetes executor pod."""

    study_id: str
    pod_name: Optional[str] = None
    worker_ip: Optional[str] = None
    status: str
    message: str

class K8sPurgeResponse(BaseModel):
    """Report from evicting terminated or dangling K8s worker pods."""

    status: str
    purged_pods_count: int
    purged_pods: List[str]
    details: str

class SweepTrialInfo(BaseModel):
    """Individual trial metrics from an Optuna hyperparameter sweep."""

    study_id: str
    trial_number: Optional[int] = None
    status: str
    loss: Optional[float] = None
    map50: Optional[float] = None
    worker_ip: Optional[str] = None
    created_at: Optional[str] = None

class SweepDetail(BaseModel):
    """Hyperparameter sweep aggregation and best trial metrics."""

    sweep_name: str
    total_trials: int
    active_trials: int
    completed_trials: int
    failed_trials: int
    best_trial_id: Optional[str] = None
    best_metric: Optional[float] = None
    metric_name: str = "mAP50"
    trials: List[SweepTrialInfo] = Field(default_factory=list)

class SweepsListResponse(BaseModel):
    """List of all registered Optuna hyperparameter sweeps."""

    total_sweeps: int
    sweeps: List[SweepDetail]

class SweepActionResponse(BaseModel):
    """Outcome of an administrative action performed on a sweep."""

    sweep_name: str
    action: str
    affected_tasks: int
    status: str
    message: str
