"""Authentication endpoints for Cluster Control."""

from collections import defaultdict
from datetime import timedelta
import time
from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.auth import (
    authenticate_user,
    change_user_password,
    create_access_token,
    get_current_user,
)
from backend.config import settings
from backend.redis_client import ClusterRepository
from backend.schemas import (
    LoginRequest,
    PasswordChangeRequest,
    TokenResponse,
    UserResponse,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

# Sliding-window in-memory rate limiter for failed logins (max 10 attempts / 60s per client IP)
_FAILED_LOGIN_ATTEMPTS: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT_MAX_ATTEMPTS = 10
_RATE_LIMIT_WINDOW_SECONDS = 60.0


def _check_rate_limit(client_ip: str) -> None:
    """Raises HTTP 429 if client_ip exceeded failed login attempts within the window."""
    now = time.monotonic()
    recent = [ts for ts in _FAILED_LOGIN_ATTEMPTS[client_ip] if (now - ts) < _RATE_LIMIT_WINDOW_SECONDS]
    _FAILED_LOGIN_ATTEMPTS[client_ip] = recent
    if len(recent) >= _RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 60 seconds and try again.",
        )


def _record_failed_attempt(client_ip: str) -> None:
    """Records a failed login timestamp for sliding-window rate limiting."""
    _FAILED_LOGIN_ATTEMPTS[client_ip].append(time.monotonic())


def _safe_audit_log(action: str, target: str, user: str, details: str, status_str: str = "SUCCESS") -> None:
    """Best-effort audit log helper that never blocks auth flows if Redis is mocked/unavailable."""
    try:
        ClusterRepository().log_admin_action(
            action=action,
            target=target,
            user=user,
            details=details,
            status=status_str,
        )
    except Exception:
        pass


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, request: Request):
    """Logs in with username and password, validating against Redis credentials.

    Args:
        payload: Login credentials payload.
        request: FastAPI request object for client IP rate-limiting and audit trail.

    Returns:
        FastAPI endpoint response payload.
    """
    client_ip = request.client.host if request.client else "127.0.0.1"
    _check_rate_limit(client_ip)

    authenticated = authenticate_user(payload.username, payload.password)
    if not authenticated:
        _record_failed_attempt(client_ip)
        _safe_audit_log(
            action="USER_LOGIN_FAILED",
            target="cluster_admin_api",
            user=payload.username,
            details=f"Failed login from {client_ip}",
            status_str="FAILED",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    _FAILED_LOGIN_ATTEMPTS.pop(client_ip, None)
    _safe_audit_log(
        action="USER_LOGIN_SUCCESS",
        target="cluster_admin_api",
        user=payload.username,
        details=f"Authenticated operator session from {client_ip}",
        status_str="SUCCESS",
    )

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": payload.username},
        expires_delta=access_token_expires,
    )
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        username=payload.username,
    )

@router.get("/me", response_model=UserResponse)
async def get_me(current_user: str = Depends(get_current_user)):
    """Returns currently authenticated user.

    Args:
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    return UserResponse(username=current_user, authenticated=True)

@router.post("/change-password")
async def change_password(
    payload: PasswordChangeRequest,
    current_user: str = Depends(get_current_user),
):
    """Changes password for the currently logged-in user.

    Args:
        payload: Contextual parameter or current authenticated user.
        current_user: Contextual parameter or current authenticated user.

    Returns:
        FastAPI endpoint response payload.
    """
    # First verify current password
    if not authenticate_user(current_user, payload.current_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password verification failed",
        )

    success = change_user_password(current_user, payload.new_password)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update password in Redis",
        )
    _safe_audit_log(
        action="PASSWORD_CHANGED",
        target=current_user,
        user=current_user,
        details="Operator password rotated via authenticated API",
        status_str="SUCCESS",
    )
    return {"status": "success", "message": "Password updated successfully"}
