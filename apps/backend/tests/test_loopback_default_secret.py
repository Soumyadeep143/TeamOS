"""The built-in signing secret only authenticates the machine it runs on.

The secret is committed to this repository, so a token signed with it proves nothing
about the sender. Production refuses to start in local mode, but a deployment that
never set TEAMOS_ENV looks exactly like a clone, so this is the last line: with the
built-in secret, a non-loopback client is refused.
"""
import pytest
from fastapi.testclient import TestClient

from app.core.config_guard import DEFAULT_LOCAL_SECRET
from app.core.security import issue_local_token
from app.main import app


def _token(user_id="user-1"):
    return {"Authorization": f"Bearer {issue_local_token(user_id)}", "X-Workspace-Id": "demo-workspace-123"}


@pytest.fixture()
def built_in_secret(monkeypatch):
    monkeypatch.delenv("TEAMOS_JWT_SECRET", raising=False)
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    monkeypatch.delenv("TEAMOS_ENV", raising=False)


def test_a_remote_client_cannot_use_the_public_default_secret(built_in_secret):
    with TestClient(app, client=("203.0.113.9", 4321)) as remote:
        response = remote.get("/member/", headers=_token())
    assert response.status_code == 401
    assert "built-in development signing secret" in response.json()["detail"]


def test_the_same_token_is_accepted_from_this_machine(built_in_secret):
    with TestClient(app) as local:
        response = local.get("/member/", headers=_token())
    assert response.status_code == 200, response.text


def test_a_configured_secret_is_accepted_from_anywhere(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    monkeypatch.setenv("TEAMOS_JWT_SECRET", "a-real-secret-that-is-not-in-git")
    assert DEFAULT_LOCAL_SECRET != "a-real-secret-that-is-not-in-git"
    with TestClient(app, client=("203.0.113.9", 4321)) as remote:
        response = remote.get("/member/", headers=_token())
    assert response.status_code == 200, response.text
