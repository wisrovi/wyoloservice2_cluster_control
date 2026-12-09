"""Kubernetes REST API helper for real pod inspection, eviction, and cleanup."""

import json
import os
import ssl
from typing import Any, Dict, List
import urllib.request


def in_k8s_cluster() -> bool:
    """Return True when running inside a Kubernetes pod with ServiceAccount credentials."""
    return bool(
        os.getenv("KUBERNETES_SERVICE_HOST")
        and os.path.exists("/var/run/secrets/kubernetes.io/serviceaccount/token")
    )


def _k8s_request(method: str, path: str, body: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Execute an authenticated Kubernetes API request inside the cluster."""
    host = os.getenv("KUBERNETES_SERVICE_HOST", "")
    port = os.getenv("KUBERNETES_SERVICE_PORT", "443")
    with open("/var/run/secrets/kubernetes.io/serviceaccount/token", "r", encoding="utf-8") as fh:
        token = fh.read().strip()
    ca_path = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
    ctx = ssl.create_default_context(cafile=ca_path) if os.path.exists(ca_path) else ssl._create_unverified_context()  # nosec B323
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/strategic-merge-patch+json" if method == "PATCH" else "application/json",
    }
    req = urllib.request.Request(f"https://{host}:{port}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, context=ctx, timeout=4.0) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def list_executor_pods(namespace: str) -> List[Dict[str, Any]]:
    """List pods in the target Kubernetes namespace."""
    data = _k8s_request("GET", f"/api/v1/namespaces/{namespace}/pods")
    return data.get("items", [])


def get_pod_events(namespace: str, pod_name: str) -> List[Dict[str, Any]]:
    """Fetch Kubernetes events associated with a specific pod."""
    data = _k8s_request("GET", f"/api/v1/namespaces/{namespace}/events?fieldSelector=involvedObject.name={pod_name}")
    events = []
    for item in data.get("items", []):
        events.append({
            "type": item.get("type", "Normal"),
            "reason": item.get("reason", "Unknown"),
            "message": item.get("message", ""),
            "timestamp": item.get("lastTimestamp") or item.get("eventTime") or "",
            "count": int(item.get("count") or 1),
        })
    return events


def delete_pod(namespace: str, pod_name: str) -> bool:
    """Delete a Kubernetes pod by name."""
    try:
        _k8s_request("DELETE", f"/api/v1/namespaces/{namespace}/pods/{pod_name}")
        return True
    except Exception:
        return False


def restart_prepull_daemonset(namespace: str, timestamp_iso: str) -> bool:
    """Trigger a rolling restart of wyolo-executor-prepull so containerd refreshes images."""
    try:
        patch = {"spec": {"template": {"metadata": {"annotations": {"kubectl.kubernetes.io/restartedAt": timestamp_iso}}}}}
        _k8s_request("PATCH", f"/apis/apps/v1/namespaces/{namespace}/daemonsets/wyolo-executor-prepull", body=patch)
        return True
    except Exception:
        return False
