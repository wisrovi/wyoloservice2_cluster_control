"""Lightweight static HTTP server for NeuralForge Cluster Admin VSCode Workbench SPA.

Serves ui/static/ on port 8501 with /health check, dynamic /config.js, and /api/ reverse proxy.
"""

import argparse
import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from proxy_helper import build_runtime_config_js, forward_api_request

try:
    from frontend import __version__ as UI_VERSION
except Exception:
    UI_VERSION = "3.2.9"

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


class WorkbenchHttpHandler(SimpleHTTPRequestHandler):
    """Custom HTTP handler serving the VSCode Workbench SPA and reverse-proxying /api/*."""

    def __init__(self, *args, **kwargs):
        """Initialize the HTTP request handler with the static directory.

        Args:
            *args: Positional arguments passed to SimpleHTTPRequestHandler.
            **kwargs: Keyword arguments passed to SimpleHTTPRequestHandler.
        """
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def end_headers(self) -> None:
        """Send no-cache HTTP headers before finalizing response headers."""
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def _handle_api_proxy_or_reject(self, method: str) -> None:
        """Forwards /api/* requests to FastAPI or returns 404 for non-API paths.

        Args:
            method: HTTP verb ('POST', 'PUT', 'DELETE', 'OPTIONS').
        """
        clean_path = self.path.split("?", 1)[0]
        if clean_path.startswith("/api/"):
            forward_api_request(self, method)
            return
        if method == "OPTIONS":
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND, f"Endpoint not found: {self.path}")

    def do_HEAD(self) -> None:  # noqa: N802
        """Handle HEAD requests for health checks and static assets."""
        clean_path = self.path.split("?", 1)[0]
        if clean_path in ("/health", "/_stcore/health", "/api/health"):
            payload = json.dumps({"status": "healthy", "service": "cluster_admin_ui", "version": UI_VERSION}).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            return
        super().do_HEAD()

    def do_GET(self) -> None:  # noqa: N802
        """Handle GET requests with health checks, config injection, /api/ proxy, and SPA routing."""
        clean_path = self.path.split("?", 1)[0]

        if clean_path in ("/health", "/_stcore/health", "/api/health"):
            payload = json.dumps({"status": "healthy", "service": "cluster_admin_ui", "version": UI_VERSION}).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        if clean_path == "/config.js":
            js_bytes = build_runtime_config_js(UI_VERSION).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/javascript")
            self.send_header("Content-Length", str(len(js_bytes)))
            self.end_headers()
            self.wfile.write(js_bytes)
            return

        if clean_path.startswith("/api/"):
            forward_api_request(self, "GET")
            return

        rel_path = clean_path.lstrip("/")
        file_path = os.path.join(STATIC_DIR, rel_path)
        if not rel_path or not os.path.exists(file_path) or os.path.isdir(file_path):
            if rel_path and not os.path.exists(file_path) and ("." in os.path.basename(rel_path)):
                self.send_error(HTTPStatus.NOT_FOUND, f"File not found: {self.path}")
                return
            self.path = "/index.html"

        super().do_GET()

    def do_POST(self) -> None:  # noqa: N802
        """Handle POST requests by reverse-proxying /api/* endpoints."""
        self._handle_api_proxy_or_reject("POST")

    def do_PUT(self) -> None:  # noqa: N802
        """Handle PUT requests by reverse-proxying /api/* endpoints."""
        self._handle_api_proxy_or_reject("PUT")

    def do_DELETE(self) -> None:  # noqa: N802
        """Handle DELETE requests by reverse-proxying /api/* endpoints."""
        self._handle_api_proxy_or_reject("DELETE")

    def do_OPTIONS(self) -> None:  # noqa: N802
        """Handle OPTIONS preflight requests for /api/* and CORS."""
        self._handle_api_proxy_or_reject("OPTIONS")

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        """Log HTTP requests to stdout.

        Args:
            format: Format string for the log message.
            *args: Positional format arguments.
        """
        sys.stdout.write(f"[WorkbenchHTTP] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()


def run_server(port: int = 8501, address: str = "0.0.0.0") -> None:
    """Start the ThreadingHTTPServer.

    Args:
        port: TCP port to bind.
        address: IP interface to bind.
    """
    mimetypes.init()
    mimetypes.add_type("text/css", ".css")
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("image/svg+xml", ".svg")

    httpd = ThreadingHTTPServer((address, port), WorkbenchHttpHandler)
    print(f"=== NeuralForge VSCode Workbench SPA v{UI_VERSION} ===")
    print(f"Serving static assets from: {STATIC_DIR}")
    print(f"Listening on: http://{address}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve NeuralForge Cluster Admin VSCode Workbench SPA.")
    parser.add_argument("--port", type=int, default=int(os.environ.get("STREAMLIT_PORT", 8501)), help="Port to bind")
    parser.add_argument("--address", type=str, default=os.environ.get("STREAMLIT_ADDRESS", "0.0.0.0"), help="Address to bind")
    args = parser.parse_args()
    run_server(port=args.port, address=args.address)
