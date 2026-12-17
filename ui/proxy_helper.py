"""Reverse-proxy helper and runtime config builder for the Workbench HTTP server."""

import json
import os
import urllib.error
import urllib.request
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
}


def build_runtime_config_js(ui_version: str) -> str:
    """Builds the dynamic /config.js script respecting protocol, NodePort, and API_PUBLIC_PORT.

    Args:
        ui_version: Active UI semantic version string.

    Returns:
        str: JavaScript source code setting window.__CLUSTER_CONFIG__.
    """
    cluster_api_env = os.environ.get("CLUSTER_API_URL", "").strip()
    api_public_port = os.environ.get("API_PUBLIC_PORT", "8001").strip() or "8001"

    return (
        "(function() {\n"
        f'  var envUrl = "{cluster_api_env}";\n'
        f'  var apiPort = "{api_public_port}";\n'
        '  var proto = (window.location && window.location.protocol) ? window.location.protocol : "http:";\n'
        '  var host = (window.location && window.location.hostname) ? window.location.hostname : "localhost";\n'
        '  var port = (window.location && window.location.port) ? String(window.location.port) : "";\n'
        '  var resolvedUrl = proto + "//" + host + ":" + apiPort;\n'
        "\n"
        '  if (envUrl && !envUrl.includes("cluster_admin_api") && !envUrl.includes("cluster-admin-api-svc") && !envUrl.includes("0.0.0.0")) {\n'
        '    resolvedUrl = envUrl.replace(/\\/$/, "");\n'
        '  } else if (port === "30851") {\n'
        '    resolvedUrl = proto + "//" + host + ":30001";\n'
        '  } else if (window.location && (port === "" || port === "80" || port === "443")) {\n'
        "    resolvedUrl = window.location.origin;\n"
        "  }\n"
        "\n"
        "  window.__CLUSTER_CONFIG__ = {\n"
        "    apiUrl: resolvedUrl,\n"
        "    apiPublicPort: apiPort,\n"
        f'    version: "{ui_version}"\n'
        "  };\n"
        "})();"
    )


def forward_api_request(handler: BaseHTTPRequestHandler, method: str) -> None:
    """Forwards an incoming /api/* HTTP request to the backend FastAPI server.

    Args:
        handler: Active HTTP request handler processing the client socket.
        method: HTTP verb ('GET', 'POST', 'PUT', 'DELETE', 'OPTIONS').
    """
    upstream_base = os.getenv("CLUSTER_API_URL", "http://cluster_admin_api:8001").rstrip("/")
    target_url = f"{upstream_base}{handler.path}"

    content_length = int(handler.headers.get("Content-Length", "0") or "0")
    body = handler.rfile.read(content_length) if content_length > 0 else None

    req_headers = {}
    for key, val in handler.headers.items():
        if key.lower() not in HOP_BY_HOP_HEADERS:
            req_headers[key] = val

    req = urllib.request.Request(url=target_url, data=body, headers=req_headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            resp_body = resp.read()
            handler.send_response(resp.status)
            for h_key, h_val in resp.headers.items():
                if h_key.lower() not in HOP_BY_HOP_HEADERS and h_key.lower() != "content-length":
                    handler.send_header(h_key, h_val)
            handler.send_header("Content-Length", str(len(resp_body)))
            handler.end_headers()
            if resp_body:
                handler.wfile.write(resp_body)
    except urllib.error.HTTPError as http_err:
        err_body = http_err.read()
        handler.send_response(http_err.code)
        content_type = http_err.headers.get("Content-Type", "application/json")
        handler.send_header("Content-Type", content_type)
        handler.send_header("Content-Length", str(len(err_body)))
        handler.end_headers()
        if err_body:
            handler.wfile.write(err_body)
    except Exception as exc:
        err_payload = json.dumps({"detail": f"Upstream API unreachable: {exc}"}).encode("utf-8")
        handler.send_response(HTTPStatus.BAD_GATEWAY)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(err_payload)))
        handler.end_headers()
        handler.wfile.write(err_payload)
