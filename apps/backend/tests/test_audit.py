"""The audit log: who changed what, and who may read it."""
import pytest
from fastapi.testclient import TestClient

from app.core.audit import audit_log
from app.main import app
from tests.conftest import ws_headers


@pytest.fixture()
def client():
    audit_log.clear()
    with TestClient(app) as test_client:
        yield test_client
    audit_log.clear()


def _share(client, headers):
    response = client.post(
        "/context/share",
        json={"type": "page", "title": "Audit target", "url": "https://example.com/audit"},
        headers=headers,
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["context_id"]


def test_a_deletion_leaves_a_record_of_who_did_it(client):
    headers = ws_headers("user-1")
    context_id = _share(client, headers)
    assert client.delete(f"/context/{context_id}", headers=headers).status_code == 204

    records = audit_log.recent("demo-workspace-123", action="context.deleted")
    assert len(records) == 1
    assert records[0].actor == "user-1"
    assert records[0].target == context_id
    assert records[0].detail["kind"] == "page"


def test_an_owner_can_read_the_log_over_http(client):
    headers = ws_headers("user-1")
    context_id = _share(client, headers)
    client.delete(f"/context/{context_id}", headers=headers)

    response = client.get("/audit/", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["workspace_id"] == "demo-workspace-123"
    assert any(record["action"] == "context.deleted" and record["actor"] == "user-1" for record in body["records"])


def test_the_log_can_be_filtered_to_one_action(client):
    headers = ws_headers("user-1")
    context_id = _share(client, headers)
    client.delete(f"/context/{context_id}", headers=headers)

    body = client.get("/audit/?action=context.deleted", headers=headers).json()
    assert body["count"] >= 1
    assert all(record["action"] == "context.deleted" for record in body["records"])


def test_a_plain_member_cannot_read_the_log(client):
    # user-2 is a member of the demo workspace, not an admin.
    assert client.get("/audit/", headers=ws_headers("user-2")).status_code == 403


def test_the_log_does_not_cross_workspaces(client):
    owner_headers = ws_headers("user-1")
    created = client.post(
        "/workspace/create",
        json={"name": "Other workspace", "description": "isolation"},
        headers=owner_headers,
    )
    assert created.status_code in (200, 201), created.text
    other_id = created.json()["workspace_id"]

    # Something happens in the other workspace, recorded under its own id.
    audit_log.record("context.deleted", workspace_id=other_id, actor="someone", target="x")

    body = client.get("/audit/", headers=owner_headers).json()
    assert body["workspace_id"] == "demo-workspace-123"
    assert all(record["workspace_id"] == "demo-workspace-123" for record in body["records"])


def test_a_provisioned_workspace_records_its_membership(client, monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTO_PROVISION", "1")
    headers = {"Authorization": ws_headers("brand-new-user")["Authorization"]}
    response = client.get("/auth/me", headers=headers)
    assert response.status_code == 200, response.text
    workspace_id = response.json()["workspace_id"]

    records = audit_log.recent(workspace_id, action="membership.created")
    assert len(records) == 1
    assert records[0].actor == "brand-new-user"
    assert records[0].detail["role"] == "owner"
