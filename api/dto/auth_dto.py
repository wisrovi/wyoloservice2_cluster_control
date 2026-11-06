"""Authentication and user session DTO models."""

from pydantic import BaseModel, Field

class LoginRequest(BaseModel):
    """Credentials payload for user authentication.

    Attributes:
        username: Administrator or operator username.
        password: User secret password string.
    """

    username: str = Field(..., json_schema_extra={"example": "wisrovi"})
    password: str = Field(..., json_schema_extra={"example": "wyoloservice"})

class TokenResponse(BaseModel):
    """Bearer access token payload returned upon successful login.

    Attributes:
        access_token: Signed JWT token string.
        token_type: Token schema type (default bearer).
        username: Authenticated username.
    """

    access_token: str
    token_type: str = "bearer"
    username: str

class PasswordChangeRequest(BaseModel):
    """Request payload for updating user password credentials.

    Attributes:
        current_password: Current user password.
        new_password: New password string to set.
    """

    current_password: str
    new_password: str

class UserResponse(BaseModel):
    """Current authenticated user profile response.

    Attributes:
        username: Name of the active user.
        authenticated: Authentication verification flag.
    """

    username: str
    authenticated: bool = True
