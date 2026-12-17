"""Configuration settings for wyoloservice2_cluster_control backend."""

import os
from typing import Optional

class Settings:
    """Cluster Control backend configuration."""

    CONTROL_HOST: str = os.getenv("CONTROL_HOST", "192.168.10.252")
    REDIS_HOST: str = os.getenv("REDIS_HOST", CONTROL_HOST)
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", "23437"))
    REDIS_DB: int = int(os.getenv("REDIS_DB", "0"))
    REDIS_PASSWORD: Optional[str] = os.getenv("REDIS_PASSWORD", None)

    REDIS_URL: str = (
        f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
        if REDIS_PASSWORD
        else f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
    )
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", REDIS_URL)
    CELERY_BACKEND_URL: str = os.getenv("CELERY_BACKEND_URL", REDIS_URL)

    # JWT Settings
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "wyolo-cluster-secret-key-production-2026")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", str(60 * 24)))

    # Initial Admin Seed
    DEFAULT_ADMIN_USER: str = os.getenv("DEFAULT_ADMIN_USER", "wisrovi")
    DEFAULT_ADMIN_PASSWORD: str = os.getenv("DEFAULT_ADMIN_PASSWORD", "wyoloservice")

settings = Settings()
