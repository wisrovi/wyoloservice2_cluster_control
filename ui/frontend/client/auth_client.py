"""Authentication frontend client mixin."""

from typing import Any, Dict
import requests

from .base_client import BaseApiClient


class AuthClientMixin(BaseApiClient):
    """Client mixin for authentication and password management."""

    def login(self, username: str, password: str) -> Dict[str, Any]:
        """Authenticates with username and password.

        Args:
            username: Operator username.
            password: Plaintext password.

        Returns:
            Dictionary containing access_token or error detail.
        """
        url = f"{self.base_url}/api/v1/auth/login"
        resp = requests.post(url, json={"username": username, "password": password})
        return resp.json()

    def change_password(
        self, token: str, current_password: str, new_password: str
    ) -> Dict[str, Any]:
        """Changes the password for the current authenticated user.

        Args:
            token: JWT token string.
            current_password: Old password.
            new_password: New password.

        Returns:
            Response dictionary with operation status.
        """
        url = f"{self.base_url}/api/v1/auth/change-password"
        payload = {"current_password": current_password, "new_password": new_password}
        resp = requests.post(url, json=payload, headers=self._headers(token))
        return resp.json()
