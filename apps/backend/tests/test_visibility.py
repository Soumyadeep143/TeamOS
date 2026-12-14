"""Per-resource visibility on shared items.

Default is workspace: sharing something with your team still means your team. 'private'
narrows it to the author and workspace admins, and the feed and search must both honour it.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import ws_headers


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def _share(client, headers, title, visibility="workspace"):
    response = client.post(
        "/context/share",
        headers=headers,
        json={"type": "page", "title": title, "url": "https://example.com/x", "visibility": visibility},
    )
    assert response.status_code in (200, 201), response.text
    return response.json()


def _titles(client, headers):
    return [item["title"] for item in client.get("/context/feed", headers=headers).json()]


def test_a_private_item_is_invisible_to_another_member(client):
    _share(client, ws_headers("user-1"), "Private note", visibility="private")

    assert "Private note" in _titles(client, ws_headers("user-1"))
    # user-2 is a plain member of the same workspace.
    assert "Private note" not in _titles(client, ws_headers("user-2"))


def test_a_private_item_is_visible_to_an_admin(client):
    admin_headers = ws_headers("user-1")
    created = client.post("/workspace/create", headers=admin_headers, json={"name": "Vis", "description": "x"})
    workspace_id = created.json()["workspace_id"]
    invite = client.post(f"/workspace/{workspace_id}/invites", headers=admin_headers, json={"role": "admin"})
    code = invite.json()["invite_code"]
    client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("user-admin"))

    owner_headers = {**admin_headers, "X-Workspace-Id": workspace_id}
    admin_ws_headers = {**ws_headers("user-admin"), "X-Workspace-Id": workspace_id}

    _share(client, owner_headers, "Owner only", visibility="private")
    assert "Owner only" in _titles(client, admin_ws_headers)


def test_search_does_not_return_a_private_item_to_another_member(client):
    _share(client, ws_headers("user-1"), "Secret roadmap", visibility="private")

    found_for_owner = client.get("/context/search", params={"q": "roadmap"}, headers=ws_headers("user-1")).json()
    found_for_member = client.get("/context/search", params={"q": "roadmap"}, headers=ws_headers("user-2")).json()
    assert any(item["title"] == "Secret roadmap" for item in found_for_owner)
    assert all(item["title"] != "Secret roadmap" for item in found_for_member)


def test_the_default_visibility_is_the_workspace(client):
    created = _share(client, ws_headers("user-1"), "Team note")
    assert created["visibility"] == "workspace"
    assert "Team note" in _titles(client, ws_headers("user-2"))


def test_the_author_can_make_an_item_private_and_back_again(client):
    created = _share(client, ws_headers("user-1"), "Toggle me")
    context_id = created["context_id"]

    hidden = client.patch(
        f"/context/{context_id}/visibility", headers=ws_headers("user-1"), json={"visibility": "private"}
    )
    assert hidden.status_code == 200, hidden.text
    assert "Toggle me" not in _titles(client, ws_headers("user-2"))

    shown = client.patch(
        f"/context/{context_id}/visibility", headers=ws_headers("user-1"), json={"visibility": "workspace"}
    )
    assert shown.status_code == 200
    assert "Toggle me" in _titles(client, ws_headers("user-2"))


def test_another_member_cannot_change_visibility(client):
    created = _share(client, ws_headers("user-1"), "Not yours")
    response = client.patch(
        f"/context/{created['context_id']}/visibility", headers=ws_headers("user-2"), json={"visibility": "private"}
    )
    assert response.status_code == 403


def test_an_unknown_visibility_is_refused(client):
    response = client.post(
        "/context/share",
        headers=ws_headers("user-1"),
        json={"type": "page", "title": "Bad", "visibility": "everyone-on-the-internet"},
    )
    assert response.status_code == 422


def test_changing_visibility_is_audited(client):
    from app.core.audit import audit_log

    created = _share(client, ws_headers("user-1"), "Audited toggle")
    client.patch(
        f"/context/{created['context_id']}/visibility", headers=ws_headers("user-1"), json={"visibility": "private"}
    )
    records = audit_log.recent("demo-workspace-123", action="context.visibility_changed")
    assert records and records[0].actor == "user-1"
    assert records[0].detail["visibility"] == "private"
