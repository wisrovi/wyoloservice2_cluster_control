"""Base Redis repository and connection pool management backed by corporate wredis."""

from typing import Any, Optional
from urllib.parse import urlparse
from celery import Celery
from wredis.hash import RedisHashManager

from backend.config import settings

_redis_client: Optional[Any] = None


def get_redis_client() -> Any:
    """Returns a connected wredis-managed Redis client instance.

    Returns:
        Any: Active Redis client connection managed by wredis RedisHashManager.
    """
    global _redis_client
    if _redis_client is None:
        parsed = urlparse(settings.REDIS_URL)
        host = parsed.hostname or settings.REDIS_HOST
        port = parsed.port or int(settings.REDIS_PORT)
        db_str = (parsed.path or "/0").lstrip("/")
        db = int(db_str) if db_str.isdigit() else int(settings.REDIS_DB)
        hm = RedisHashManager(host=host, port=port, db=db, verbose=False)
        conn_kwargs = hm.redis_client.connection_pool.connection_kwargs
        conn_kwargs["decode_responses"] = False
        conn_kwargs["socket_timeout"] = 5
        conn_kwargs["socket_connect_timeout"] = 5
        if parsed.password:
            conn_kwargs["password"] = parsed.password
        _redis_client = hm.redis_client
    return _redis_client


def get_celery_app() -> Celery:
    """Initializes or retrieves the Celery application instance.

    Returns:
        Celery: Configured Celery application instance.
    """
    app = Celery(
        "wyoloservice",
        broker=settings.CELERY_BROKER_URL,
        backend=settings.CELERY_BACKEND_URL,
        broker_transport_options={"visibility_timeout": 604800},
    )
    app.conf.update(broker_transport_options={"visibility_timeout": 604800})
    return app


class BaseRepository:
    """Foundational Redis repository providing connection handle and safe key readers."""

    def __init__(self, client: Optional[Any] = None):
        """Initializes the repository with a Redis client.

        Args:
            client: Optional pre-configured Redis client instance.
        """
        self.client = client or get_redis_client()

    def read_wyolo_key(self, key: Any, preferred_field: str = "results") -> Optional[bytes]:
        """Reads a wyolo Redis key safely whether stored as a Hash or a String.

        Prevents Redis WRONGTYPE errors on `wyolo:results:*`, `wyolo:errors:*`,
        and `wyolo:request:*` keys written via `wredis.hash.RedisHashManager`.

        Args:
            key: Redis key name (str or bytes) to inspect.
            preferred_field: Preferred hash field name ('results', 'error', 'config').

        Returns:
            Optional[bytes]: Raw UTF-8 encoded payload bytes, or None if missing.
        """
        try:
            key_type = self.client.type(key)
        except Exception:
            key_type = None

        t_str = key_type.decode("utf-8").lower() if isinstance(key_type, bytes) else str(key_type or "").lower()
        if t_str == "hash":
            val = self.client.hget(key, preferred_field)
            if val is not None:
                return val if isinstance(val, bytes) else str(val).encode("utf-8")
            all_fields = self.client.hgetall(key) or {}
            for first_val in all_fields.values():
                return first_val if isinstance(first_val, bytes) else str(first_val).encode("utf-8")
            return None
        if t_str == "string":
            val = self.client.get(key)
            if val is None:
                return None
            return val if isinstance(val, bytes) else str(val).encode("utf-8")
        return None


BaseRedisRepository = BaseRepository
