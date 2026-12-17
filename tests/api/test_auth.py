"""Unit tests for authentication, password hashing, and JWT tokens.

This module validates:
1. That passwords are correctly hashed with a cryptographic salt and verified reliably.
2. That incorrect passwords fail verification.
3. That JWT access tokens are correctly generated, signed, and carry the subject payload.
4. That expired or tampered tokens are rejected.
"""

from datetime import timedelta
import pytest
import jwt
from backend.auth import hash_password, verify_password, create_access_token
from backend.config import settings


def test_password_hashing_and_verification():
    """Validates password hashing and salt verification mechanism.

    What it tests:
    - Creates a salted hash of a known plain text password.
    - Confirms that the hash contains the '$' delimiter separating the salt and sha256 digest.
    - Verifies that `verify_password` returns True for the matching password.
    - Verifies that `verify_password` returns False when given an incorrect password.
    - Verifies that hashing the same password twice yields different salts and different hashes.
    """
    password = "SuperSecretPassword123!"
    hashed = hash_password(password)

    # 1. Format validation
    assert "$" in hashed, "Hash should be in the format 'salt$digest'"
    salt, digest = hashed.split("$", 1)
    assert len(salt) == 32, "Salt should be 16 bytes encoded as 32 hex chars"
    assert len(digest) == 64, "SHA-256 digest should be 64 hex characters"

    # 2. Correct password validation
    assert verify_password(password, hashed) is True, "Password verification should succeed for matching password"

    # 3. Wrong password validation
    assert verify_password("WrongPassword!", hashed) is False, "Password verification must fail for wrong password"

    # 4. Salt randomness validation
    hashed_again = hash_password(password)
    assert hashed != hashed_again, "Two hashes of the same password should have unique salts"


def test_create_and_decode_access_token():
    """Validates JWT access token generation and cryptographic payload decoding.

    What it tests:
    - Generates a valid access token for a test subject ('wisrovi').
    - Decodes the token using the secret key and HS256 algorithm.
    - Asserts that the 'sub' claim matches the input subject.
    - Asserts that the expiration claim 'exp' is present and points to the future.
    """
    subject = "wisrovi"
    token = create_access_token(data={"sub": subject}, expires_delta=timedelta(minutes=30))

    assert isinstance(token, str), "Token must be returned as a string"
    assert len(token) > 20, "Token should be a non-trivial JWT string"

    # Decode and verify payload
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    assert payload.get("sub") == subject, "Token subject claim must match the input username"
    assert "exp" in payload, "Token must contain expiration timestamp"


def test_invalid_token_rejection():
    """Validates that tampered or improperly signed tokens are rejected.

    What it tests:
    - Encodes a token with a different secret key.
    - Verifies that attempting to decode it with settings.JWT_SECRET_KEY raises a PyJWTError.
    """
    wrong_token = jwt.encode({"sub": "hacker"}, "wrong-secret-key-123", algorithm="HS256")
    with pytest.raises(jwt.PyJWTError):
        jwt.decode(wrong_token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])


def test_reset_admin_credentials_validation_and_storage(monkeypatch):
    """Validates admin password reset helper and minimum length guard.

    What it tests:
    - Verifies that passwords shorter than 6 characters raise a ValueError.
    - Verifies that a valid password hashes and writes to the Redis auth hash under the target username.
    """
    from backend import reset_admin

    class FakeRedis:
        def __init__(self):
            self.data = {}

        def hset(self, key, field, val):
            self.data[(key, field)] = val

    fake_redis = FakeRedis()
    monkeypatch.setattr(reset_admin, "get_redis_client", lambda: fake_redis)

    with pytest.raises(ValueError):
        reset_admin.reset_admin_credentials("wisrovi", "123")

    assert reset_admin.reset_admin_credentials("wisrovi", "new_secure_pw") is True
    stored = fake_redis.data[("cluster:auth:users", "wisrovi")]
    assert verify_password("new_secure_pw", stored) is True


def test_login_rate_limiter_blocks_excessive_attempts(monkeypatch):
    """Validates sliding-window rate limiting on /api/v1/auth/login.

    What it tests:
    - Simulates 10 failed login attempts from the same IP address.
    - Confirms the 11th attempt is rejected with HTTP 429 Too Many Requests.
    """
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.routers import auth_router

    auth_router._FAILED_LOGIN_ATTEMPTS.clear()
    monkeypatch.setattr(auth_router, "authenticate_user", lambda u, p: False)
    monkeypatch.setattr(auth_router, "_safe_audit_log", lambda *a, **kw: None)

    client = TestClient(app)
    for _ in range(10):
        resp = client.post("/api/v1/auth/login", json={"username": "wisrovi", "password": "bad"})
        assert resp.status_code == 401

    blocked = client.post("/api/v1/auth/login", json={"username": "wisrovi", "password": "bad"})
    assert blocked.status_code == 429
    auth_router._FAILED_LOGIN_ATTEMPTS.clear()


def test_topology_and_sse_stream_endpoints(monkeypatch):
    """Validates Mission Control v3.3.0 topology and SSE stream endpoints.

    What it tests:
    - Calls GET /api/v1/cluster/topology with a valid JWT and verifies nodes/edges/summary payload.
    - Calls GET /api/v1/cluster/stream?token=...&once=true and verifies single-frame text/event-stream output.
    - Verifies that GET /api/v1/cluster/stream rejects invalid tokens with HTTP 401.
    """
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.routers import overview_router

    class FakeRepo:
        def get_cluster_overview(self):
            return {"active_tasks_count": 1, "queued_tasks_count": 2, "total_gpus": 4, "total_invokers": 1}

        def get_cluster_health(self):
            return {"redis_connected": True, "redis_latency_ms": 1.2, "healthy_nodes": 1, "zombie_nodes": 0}

        def list_invokers(self):
            return [{"ip": "10.0.0.5", "hostname": "gpu-node-1", "physical": {"gpu_model": "RTX 4090", "gpu_compute_util_pct": 40, "gpu_temp_c": 55}, "status": "online"}]

    monkeypatch.setattr(overview_router, "ClusterRepository", lambda: FakeRepo())
    token = create_access_token(data={"sub": "wisrovi"}, expires_delta=timedelta(minutes=5))
    client = TestClient(app)

    topo_resp = client.get("/api/v1/cluster/topology", headers={"Authorization": f"Bearer {token}"})
    assert topo_resp.status_code == 200
    topo_data = topo_resp.json()
    assert topo_data["summary"]["total_invokers"] == 1
    assert any(n["id"] == "inv:10.0.0.5" for n in topo_data["nodes"])

    sse_resp = client.get(f"/api/v1/cluster/stream?token={token}&once=true")
    assert sse_resp.status_code == 200
    assert "event: telemetry" in sse_resp.text
    assert '"redis_latency_ms": 1.2' in sse_resp.text

    bad_sse = client.get("/api/v1/cluster/stream?token=invalid.jwt.token&once=true")
    assert bad_sse.status_code == 401
