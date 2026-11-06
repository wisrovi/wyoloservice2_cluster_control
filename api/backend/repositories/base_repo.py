"""Base Redis repository and connection pool management."""

from typing import Optional
import redis
from celery import Celery

from backend.config import settings

_redis_pool: Optional[redis.ConnectionPool] = None

def get_redis_client() -> redis.Redis:
    """Returns a connected Redis client instance.

    Returns:
        redis.Redis: Active Redis client connection.
    """
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = redis.ConnectionPool.from_url(
            settings.REDIS_URL,
            decode_responses=False,
            socket_timeout=5,
            socket_connect_timeout=5,
        )
    return redis.Redis(connection_pool=_redis_pool)

def get_celery_app() -> Celery:
    """Initializes or retrieves the Celery application instance.

    Returns:
        Celery: Configured Celery application instance.
    """
    return Celery(
        "wyoloservice",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_BACKEND_URL,
    )

class BaseRepository:
    """Foundational Redis repository providing connection handle."""

    def __init__(self, client: Optional[redis.Redis] = None):
        """Initializes the repository with a Redis client.

        Args:
            client: Optional pre-configured Redis client instance.
        """
        self.client = client or get_redis_client()

BaseRedisRepository = BaseRepository
