"""Rate limiting on the endpoint that mints identities."""
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.rate_limit import FixedWindowLimiter, dev_token_limiter
from app.main import app


@pytest.fixture()
def client():
    dev_token_limiter.reset()
    with TestClient(app) as test_client:
        yield test_client
    dev_token_limiter.reset()


def test_the_limiter_refuses_past_its_limit():
    limiter = FixedWindowLimiter(limit=3, window_seconds=60)
    for _ in range(3):
        limiter.check("client")
    with pytest.raises(HTTPException) as raised:
        limiter.check("client")
    assert raised.value.status_code == 429
    assert raised.value.headers["Retry-After"]


def test_clients_are_counted_separately():
    limiter = FixedWindowLimiter(limit=1, window_seconds=60)
    limiter.check("a")
    limiter.check("b")
    with pytest.raises(HTTPException):
        limiter.check("a")


def test_the_window_expires():
    limiter = FixedWindowLimiter(limit=1, window_seconds=0)
    limiter.check("client")
    limiter.check("client")  # a zero-second window has already rolled over


def test_dev_token_is_rate_limited_over_http(client):
    for _ in range(20):
        response = client.post("/auth/dev-token", json={"user_id": "user-1"})
        assert response.status_code == 200, response.text
    blocked = client.post("/auth/dev-token", json={"user_id": "user-1"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
