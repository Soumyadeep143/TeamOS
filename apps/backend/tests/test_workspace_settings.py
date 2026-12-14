"""Workspace settings: rename and describe, by an owner or admin, recorded."""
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


def test_an_owner_can_rename_the_workspace(client):
    response = client.patch(
        "/workspace/demo-workspace-123", headers=ws_headers("user-1"), json={"name": "Platform team"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Platform team"

    read_back = client.get("/workspace/demo-workspace-123", headers=ws_headers("user-1"))
    assert read_back.json()["name"] == "Platform team"


def test_a_description_can_be_changed_on_its_own(client):
    response = client.patch(
        "/workspace/demo-workspace-123", headers=ws_headers("user-1"), json={"description": "Browser research"}
    )
    assert response.status_code == 200
    assert response.json()["description"] == "Browser research"
    assert response.json()["name"] == "TeamOS Demo Workspace"


def test_a_plain_member_cannot_change_settings(client):
    response = client.patch(
        "/workspace/demo-workspace-123", headers=ws_headers("user-2"), json={"name": "Hijacked"}
    )
    assert response.status_code == 403


def test_an_empty_name_is_refused(client):
    response = client.patch("/workspace/demo-workspace-123", headers=ws_headers("user-1"), json={"name": ""})
    assert response.status_code == 422


def test_a_change_with_nothing_in_it_is_refused(client):
    response = client.patch("/workspace/demo-workspace-123", headers=ws_headers("user-1"), json={})
    assert response.status_code == 400


def test_a_change_is_audited_with_the_fields_that_changed(client):
    client.patch("/workspace/demo-workspace-123", headers=ws_headers("user-1"), json={"name": "Audited"})
    records = audit_log.recent("demo-workspace-123", action="workspace.updated")
    assert records and records[0].actor == "user-1"
    assert records[0].detail["fields"] == ["name"]
