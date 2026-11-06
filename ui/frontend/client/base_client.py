"""Base HTTP client for NeuralForge Cluster Control frontend."""

import os
from typing import Dict, Optional
import requests

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8001")


class BaseApiClient:
    """Base API client handling URL resolution and headers."""

    def __init__(self, base_url: str = API_BASE_URL) -> None:
        """Initializes the base API client.

        Args:
            base_url: Base URL string pointing to FastAPI backend.
        """
        self.base_url = base_url.rstrip("/")

    def _headers(self, token: Optional[str] = None) -> Dict[str, str]:
        """Constructs request headers including Bearer authorization.

        Args:
            token: Optional JWT access token string.

        Returns:
            Dictionary of HTTP headers.
        """
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers
