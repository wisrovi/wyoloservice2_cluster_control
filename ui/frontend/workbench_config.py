"""VSCode Workbench Navigation and Activity Groups Configuration.

Provides metadata and mappings for activities, explorer groups, and views.
"""

from typing import Dict, List, Tuple, Any

ACTIVITY_GROUPS: Dict[str, Any] = {
    "explorer": {
        "title": "EXPLORER",
        "icon": "📁",
        "short_name": "Explorer",
        "description": "Cluster Topology & Storage",
        "badge": "22 GPUs",
        "views": [
            {
                "name": "📊 Operations Center",
                "file": "overview.cluster",
                "badge": "LIVE",
                "badge_color": "#10B981",
                "desc": "Real-time topology, health & watchdog",
            },
            {
                "name": "⚙️ Nodes & Invokers",
                "file": "nodes.invokers",
                "badge": "11 NODES",
                "badge_color": "#007ACC",
                "desc": "Invoker cluster fabric & broadcast pull",
            },
            {
                "name": "📁 Storage & Volumes",
                "file": "storage.volumes",
                "badge": "CIFS",
                "badge_color": "#8B5CF6",
                "desc": "Samba dataset shares & MinIO S3",
            },
        ],
    },
    "run": {
        "title": "RUN & DISPATCH",
        "icon": "🚀",
        "short_name": "Run",
        "description": "Workload Scheduler & History",
        "badge": "HPO",
        "views": [
            {
                "name": "🚀 Dispatch & Scheduler",
                "file": "dispatch.yaml",
                "badge": "SCHEDULE",
                "badge_color": "#F59E0B",
                "desc": "Workload dispatch & day/night scheduler",
            },
            {
                "name": "📈 Job History",
                "file": "jobs.history",
                "badge": "MLFLOW",
                "badge_color": "#6366F1",
                "desc": "MLflow runs, Optuna trials & training logs",
            },
            {
                "name": "🏆 GPU Benchmarks",
                "file": "benchmarks.results",
                "badge": "PERF",
                "badge_color": "#EC4899",
                "desc": "FP32/FP16 TFLOPS ranking & VRAM latency",
            },
        ],
    },
    "monitor": {
        "title": "MONITORING & TELEMETRY",
        "icon": "📋",
        "short_name": "Monitor",
        "description": "Task Queues & FinOps Telemetry",
        "badge": "QUEUES",
        "views": [
            {
                "name": "📋 Tasks & Queues Monitor",
                "file": "tasks.queues",
                "badge": "CELERY",
                "badge_color": "#007ACC",
                "desc": "Live Celery queues, worker tasks & DLQ",
            },
            {
                "name": "🌿 FinOps & Energy (Green AI)",
                "file": "finops.energy",
                "badge": "FINOPS",
                "badge_color": "#10B981",
                "desc": "kWh consumption, CO2 footprint & cost metrics",
            },
            {
                "name": "🔬 Cluster Capabilities",
                "file": "capabilities.matrix",
                "badge": "FEATURES",
                "badge_color": "#3B82F6",
                "desc": "Hardware acceleration & AI feature matrix",
            },
        ],
    },
    "settings": {
        "title": "SETTINGS & GOVERNANCE",
        "icon": "⚙️",
        "short_name": "Settings",
        "description": "Security Audit & System Maintenance",
        "badge": "ADMIN",
        "views": [
            {
                "name": "📜 Audit & Security",
                "file": "audit.security",
                "badge": "RBAC",
                "badge_color": "#EF4444",
                "desc": "Immutable security logs, alerts & access control",
            },
            {
                "name": "🛠️ Maintenance & Settings",
                "file": "settings.cluster",
                "badge": "SYSTEM",
                "badge_color": "#858585",
                "desc": "Scheduler rules, alerts & maintenance controls",
            },
        ],
    },
}


def build_navigation_mappings() -> Tuple[List[str], Dict[str, str], Dict[str, str]]:
    """Builds navigation lookup structures from activity groups.

    Returns:
        Tuple of (all_pages list, page_to_category dict, page_to_file dict).
    """
    all_pages: List[str] = []
    page_to_category: Dict[str, str] = {}
    page_to_file: Dict[str, str] = {}

    for cat_key, cat_data in ACTIVITY_GROUPS.items():
        for view_item in cat_data.get("views", []):
            name = view_item["name"]
            all_pages.append(name)
            page_to_category[name] = cat_key
            page_to_file[name] = view_item["file"]

    return all_pages, page_to_category, page_to_file
