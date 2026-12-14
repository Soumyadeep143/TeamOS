"""Workspace invitations, and the hole they close.

Before this, the join route used the invite code as the workspace id and added the caller
to any workspace whose id they knew. The first test below is the control: it fails on that
behaviour and passes only because a workspace id is now refused.
"""
import time

import pytest
from fastapi.testclient import TestClient

from app.core.store import db
from app.main import app
from tests.conftest import ws_headers


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


def _owner():
    return ws_headers("user-1")  # owner of the demo workspace


def _new_workspace(client, owner="user-owner"):
    headers = ws_headers(owner)
    created = client.post("/workspace/create", headers=headers, json={"name": "Invites", "description": "x"})
    assert created.status_code in (200, 201), created.text
    return created.json()["workspace_id"], headers


def _invite(client, workspace_id, headers, **body):
    payload = {"role": "member", "max_uses": 1, **body}
    response = client.post(f"/workspace/{workspace_id}/invites", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()["invite_code"]


def test_a_workspace_id_is_not_an_invitation(client):
    workspace_id, _ = _new_workspace(client)
    response = client.post(
        "/workspace/join",
        json={"invite_code": workspace_id},
        headers=ws_headers("stranger"),
    )
    assert response.status_code in (404, 410, 422), response.text
    assert db.role_for(workspace_id, "stranger") is None


def test_an_invitation_adds_the_member_with_its_role(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers, role="admin")

    joined = client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("newcomer"))
    assert joined.status_code == 200, joined.text
    assert db.role_for(workspace_id, "newcomer") == "admin"
    assert "newcomer" in joined.json()["members"]


def test_an_invitation_is_single_use_by_default(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers)

    assert client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("first")).status_code == 200
    second = client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("second"))
    assert second.status_code == 410
    assert "already been used" in second.json()["detail"]


def test_a_multi_use_invitation_stops_at_its_limit(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers, max_uses=2)

    assert client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("a")).status_code == 200
    assert client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("b")).status_code == 200
    assert client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("c")).status_code == 410


def test_an_expired_invitation_is_refused(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers, expires_in_seconds=60)
    db.invites[code]["expires_at"] = time.time() - 1

    response = client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("late"))
    assert response.status_code == 410
    assert "expired" in response.json()["detail"]


def test_a_revoked_invitation_is_refused(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers)

    assert client.delete(f"/workspace/{workspace_id}/invites/{code}", headers=headers).status_code == 204
    response = client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("blocked"))
    assert response.status_code == 410
    assert "revoked" in response.json()["detail"]


def test_a_plain_member_cannot_mint_an_invitation(client):
    workspace_id, headers = _new_workspace(client)
    # user-2 is a plain member of the demo workspace, not of this one, so use a member there.
    response = client.post(
        f"/workspace/{workspace_id}/invites",
        headers=ws_headers("user-2"),
        json={"role": "member"},
    )
    assert response.status_code == 403


def test_owner_cannot_be_invited_into_existence(client):
    workspace_id, headers = _new_workspace(client)
    response = client.post(
        f"/workspace/{workspace_id}/invites", headers=headers, json={"role": "owner"}
    )
    assert response.status_code == 400
    assert "owner" not in response.json()["detail"] or "member, admin" in response.json()["detail"]


def test_the_invite_list_does_not_echo_the_token(client):
    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers)

    listed = client.get(f"/workspace/{workspace_id}/invites", headers=headers)
    assert listed.status_code == 200
    body = listed.json()
    assert body["count"] == 1
    assert code not in listed.text
    assert body["invites"][0]["uses"] == 0


def test_joining_writes_an_audit_record(client):
    from app.core.audit import audit_log

    workspace_id, headers = _new_workspace(client)
    code = _invite(client, workspace_id, headers)
    client.post("/workspace/join", json={"invite_code": code}, headers=ws_headers("audited"))

    records = audit_log.recent(workspace_id)
    actions = [r.action for r in records]
    assert "invite.created" in actions
    assert "membership.joined" in actions
    joined = [r for r in records if r.action == "membership.joined"][0]
    assert joined.actor == "audited"
    assert joined.detail["role"] == "member"
