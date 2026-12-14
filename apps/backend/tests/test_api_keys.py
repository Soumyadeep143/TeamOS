"""Workspace-owned API keys: creation, storage, scopes, workspace binding, revocation."""
import pytest
from fastapi.testclient import TestClient

from app.core.audit import audit_log
from app.core.store import db
from app.main import app
from tests.conftest import ws_headers

DEMO = "demo-workspace-123"


@pytest.fixture()
def client():
    audit_log.clear()
    with TestClient(app) as test_client:
        yield test_client
    audit_log.clear()


def _create_key(client, scopes=("read",), name="CI script"):
    response = client.post(
        f"/workspace/{DEMO}/api-keys", headers=ws_headers("user-1"), json={"name": name, "scopes": list(scopes)}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _as_key(secret, workspace=DEMO):
    return {"Authorization": f"Bearer {secret}", "X-Workspace-Id": workspace}


def test_a_key_is_returned_once_and_only_its_hash_is_stored(client):
    created = _create_key(client)
    assert created["key"].startswith("tk_")

    listed = client.get(f"/workspace/{DEMO}/api-keys", headers=ws_headers("user-1")).json()
    assert listed["count"] == 1
    assert created["key"] not in str(listed)  # the plaintext is never returned again
    assert listed["keys"][0]["prefix"] == created["prefix"]

    stored = db.api_keys[created["key_id"]]
    assert stored["secret_hash"] != created["key"]
    assert len(stored["secret_hash"]) == 64


def test_a_read_key_can_read(client):
    created = _create_key(client, scopes=("read",))
    response = client.get("/context/feed", headers=_as_key(created["key"]))
    assert response.status_code == 200, response.text


def test_a_read_key_cannot_write(client):
    created = _create_key(client, scopes=("read",))
    response = client.post(
        "/context/share", headers=_as_key(created["key"]), json={"type": "page", "title": "From a script"}
    )
    assert response.status_code == 403
    assert "read scope only" in response.json()["detail"]


def test_a_write_key_can_write(client):
    created = _create_key(client, scopes=("read", "write"))
    response = client.post(
        "/context/share", headers=_as_key(created["key"]), json={"type": "page", "title": "From a script"}
    )
    assert response.status_code in (200, 201), response.text


def test_a_key_is_bound_to_its_own_workspace(client):
    created = _create_key(client)
    other = client.post("/workspace/create", headers=ws_headers("user-9"), json={"name": "Elsewhere", "description": "x"})
    other_id = other.json()["workspace_id"]

    response = client.get("/context/feed", headers=_as_key(created["key"], workspace=other_id))
    assert response.status_code == 403
    assert other_id not in response.text


def test_a_revoked_key_stops_working(client):
    created = _create_key(client)
    assert client.get("/context/feed", headers=_as_key(created["key"])).status_code == 200

    revoked = client.delete(f"/workspace/{DEMO}/api-keys/{created['key_id']}", headers=ws_headers("user-1"))
    assert revoked.status_code == 204
    assert client.get("/context/feed", headers=_as_key(created["key"])).status_code == 401


def test_a_plain_member_cannot_mint_or_list_keys(client):
    assert client.post(
        f"/workspace/{DEMO}/api-keys", headers=ws_headers("user-2"), json={"name": "nope"}
    ).status_code == 403
    assert client.get(f"/workspace/{DEMO}/api-keys", headers=ws_headers("user-2")).status_code == 403


def test_an_unknown_scope_is_refused(client):
    response = client.post(
        f"/workspace/{DEMO}/api-keys", headers=ws_headers("user-1"), json={"name": "x", "scopes": ["admin"]}
    )
    assert response.status_code == 400


def test_a_key_cannot_manage_keys(client):
    created = _create_key(client, scopes=("read", "write"))
    response = client.post(
        f"/workspace/{DEMO}/api-keys", headers=_as_key(created["key"]), json={"name": "escalate"}
    )
    assert response.status_code == 403


def test_creation_and_revocation_are_audited(client):
    created = _create_key(client)
    client.delete(f"/workspace/{DEMO}/api-keys/{created['key_id']}", headers=ws_headers("user-1"))
    actions = [record.action for record in audit_log.recent(DEMO)]
    assert "api_key.created" in actions
    assert "api_key.revoked" in actions
