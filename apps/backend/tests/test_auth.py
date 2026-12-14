"""Authentication and workspace isolation.

These are the tests the product hangs on: without them "multi workspace" is a
claim, not a property. Each one calls the running app through TestClient with a
real signed token and asserts on the status code the service actually returns.
"""
import os

import pytest
from fastapi.testclient import TestClient
from jwt import encode as jwt_encode

from app.core.security import AUDIENCE, _local_secret, issue_local_token
from app.core.store import db
from app.main import app

from tests.conftest import DEMO_WORKSPACE_ID, bearer, ws_headers

client = TestClient(app)


def make_workspace(owner: str = "user-1", name: str = "Second workspace") -> str:
    response = client.post("/workspace/create", json={"name": name, "description": "isolation test"}, headers=bearer(owner))
    assert response.status_code == 201
    return response.json()["workspace_id"]


# ---- authentication ---------------------------------------------------------

def test_health_is_public_and_reports_auth_mode():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["auth_mode"] == "local"


@pytest.mark.parametrize(
    "path",
    ["/member/", "/task/", "/context/feed", "/progress/", "/timeline/", "/notification/", "/auth/me"],
)
def test_workspace_routes_require_a_token(path):
    response = client.get(path)
    assert response.status_code == 401
    assert response.headers.get("www-authenticate", "").startswith("Bearer")


def test_missing_token_is_401_not_403():
    # A caller with no token must be told to authenticate, not that they lack a role.
    assert client.get("/context/feed").status_code == 401


def test_garbage_token_is_401():
    response = client.get("/context/feed", headers={"Authorization": "Bearer not-a-jwt"})
    assert response.status_code == 401


def test_token_signed_with_wrong_secret_is_401():
    forged = jwt_encode(
        {"sub": "user-1", "aud": AUDIENCE, "iss": "teamos-local"},
        "the-wrong-secret",
        algorithm="HS256",
    )
    response = client.get("/context/feed", headers={"Authorization": f"Bearer {forged}"})
    assert response.status_code == 401


def test_token_with_wrong_audience_is_401():
    wrong_aud = jwt_encode(
        {"sub": "user-1", "aud": "some-other-service", "iss": "teamos-local"},
        _local_secret(),
        algorithm="HS256",
    )
    response = client.get("/context/feed", headers={"Authorization": f"Bearer {wrong_aud}"})
    assert response.status_code == 401


def test_expired_token_is_401():
    expired = jwt_encode(
        {"sub": "user-1", "aud": AUDIENCE, "exp": 1, "iss": "teamos-local"},
        _local_secret(),
        algorithm="HS256",
    )
    response = client.get("/context/feed", headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    assert "expired" in response.json()["detail"]


def test_identity_endpoint_lists_only_the_callers_workspaces():
    response = client.get("/auth/me", headers=bearer("user-2"))
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == "user-2"
    assert body["workspace_id"] == DEMO_WORKSPACE_ID
    assert body["role"] == "member"
    assert [w["workspace_id"] for w in body["workspaces"]] == [DEMO_WORKSPACE_ID]


def test_user_without_any_workspace_is_refused_cleanly():
    response = client.get("/context/feed", headers=bearer("user-without-workspace"))
    assert response.status_code == 403
    assert "no workspace" in response.json()["detail"].lower()


def test_dev_token_route_issues_a_usable_token():
    response = client.post("/auth/dev-token", json={"user_id": "user-1"})
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert client.get("/context/feed", headers={"Authorization": f"Bearer {token}"}).status_code == 200


# ---- workspace isolation ----------------------------------------------------

def test_member_cannot_read_another_workspaces_feed():
    other = make_workspace(owner="user-9")
    client.post(
        "/context/share",
        json={"type": "page", "title": "Secret page", "url": "https://secret.example"},
        headers=ws_headers("user-9", other),
    )

    response = client.get("/context/feed", headers=ws_headers("user-1", other))
    assert response.status_code == 403

    own_feed = client.get("/context/feed", headers=ws_headers("user-1", DEMO_WORKSPACE_ID))
    assert own_feed.status_code == 200
    assert all(item["title"] != "Secret page" for item in own_feed.json())


def test_member_cannot_read_another_workspaces_tasks():
    other = make_workspace(owner="user-9")
    client.post("/task/", json={"title": "Their task", "assignee": "user-9", "checklist": []}, headers=ws_headers("user-9", other))

    assert client.get("/task/", headers=ws_headers("user-1", other)).status_code == 403
    own = client.get("/task/", headers=ws_headers("user-1", DEMO_WORKSPACE_ID))
    assert own.status_code == 200
    assert all(task["title"] != "Their task" for task in own.json())


def test_member_cannot_read_another_workspaces_members():
    other = make_workspace(owner="user-9")
    assert client.get("/member/", headers=ws_headers("user-1", other)).status_code == 403


def test_member_cannot_search_another_workspaces_context():
    other = make_workspace(owner="user-9")
    response = client.get("/context/search", params={"q": "secret"}, headers=ws_headers("user-1", other))
    assert response.status_code == 403


def test_workspace_ids_are_not_disclosed_to_outsiders():
    other = make_workspace(owner="user-9")
    response = client.get(f"/workspace/{other}", headers=bearer("user-1"))
    assert response.status_code == 403
    assert other not in response.text


def test_two_members_of_the_same_workspace_can_read_it():
    second = make_workspace(owner="user-1", name="Shared")
    # A workspace id is not an invitation; this used to be the way in, which meant anyone
    # who knew an id could join. The invite is minted by the owner and then used.
    invite = client.post(
        f"/workspace/{second}/invites", json={"role": "member"}, headers=ws_headers("user-1")
    )
    assert invite.status_code == 201, invite.text
    joined = client.post(
        "/workspace/join", json={"invite_code": invite.json()["invite_code"]}, headers=bearer("user-2")
    )
    assert joined.status_code == 200

    response = client.get("/context/feed", headers=ws_headers("user-2", second))
    assert response.status_code == 200
    assert response.json() == []


def test_share_lands_in_the_callers_workspace_only():
    second = make_workspace(owner="user-1", name="Shared")
    client.post(
        "/context/share",
        json={"type": "highlight", "title": "Only in shared", "text_content": "note"},
        headers=ws_headers("user-1", second),
    )
    demo = client.get("/context/feed", headers=ws_headers("user-1", DEMO_WORKSPACE_ID)).json()
    shared = client.get("/context/feed", headers=ws_headers("user-1", second)).json()
    assert all(item["title"] != "Only in shared" for item in demo)
    assert any(item["title"] == "Only in shared" for item in shared)


# ---- roles ------------------------------------------------------------------

def test_member_cannot_change_another_members_presence():
    response = client.patch(
        "/member/user-1",
        json={"status": "busy"},
        headers=ws_headers("user-2", DEMO_WORKSPACE_ID),
    )
    assert response.status_code == 403
    assert "your own presence" in response.json()["detail"].lower()


def test_owner_can_change_another_members_presence():
    response = client.patch(
        "/member/user-2",
        json={"status": "idle"},
        headers=ws_headers("user-1", DEMO_WORKSPACE_ID),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "idle"


def test_member_can_change_their_own_presence():
    response = client.patch(
        "/member/user-2",
        json={"status": "busy", "current_activity": "Reviewing"},
        headers=ws_headers("user-2", DEMO_WORKSPACE_ID),
    )
    assert response.status_code == 200
    assert response.json()["current_activity"] == "Reviewing"


def test_member_cannot_delete_someone_elses_shared_item():
    created = client.post(
        "/context/share",
        json={"type": "page", "title": "Owner's find", "url": "https://example.com/x"},
        headers=ws_headers("user-1", DEMO_WORKSPACE_ID),
    ).json()

    denied = client.delete(f"/context/{created['context_id']}", headers=ws_headers("user-2", DEMO_WORKSPACE_ID))
    assert denied.status_code == 403

    allowed = client.delete(f"/context/{created['context_id']}", headers=ws_headers("user-1", DEMO_WORKSPACE_ID))
    assert allowed.status_code == 204
    feed = client.get("/context/feed", headers=ws_headers("user-1", DEMO_WORKSPACE_ID)).json()
    assert all(item["context_id"] != created["context_id"] for item in feed)


# ---- websocket --------------------------------------------------------------

def test_websocket_without_token_is_rejected():
    with pytest.raises(Exception):
        with client.websocket_connect(f"/ws/{DEMO_WORKSPACE_ID}") as websocket:
            websocket.receive_json()


def test_websocket_with_a_valid_member_token_connects():
    token = issue_local_token("user-1")
    with client.websocket_connect(f"/ws/{DEMO_WORKSPACE_ID}?token={token}") as websocket:
        client.patch(
            "/member/user-1",
            json={"status": "busy", "current_activity": "Testing the socket"},
            headers=ws_headers("user-1"),
        )
        message = websocket.receive_json()
        assert message["event"] == "USER_BUSY"


def test_websocket_rejects_a_non_member():
    other = make_workspace(owner="user-9")
    token = issue_local_token("user-1")
    with pytest.raises(Exception):
        with client.websocket_connect(f"/ws/{other}?token={token}") as websocket:
            websocket.receive_json()


def test_broadcast_does_not_cross_workspaces():
    other = make_workspace(owner="user-1", name="Other room")
    token_other = issue_local_token("user-1")
    with client.websocket_connect(f"/ws/{other}?token={token_other}") as socket_other:
        client.post(
            "/task/",
            json={"title": "Demo task", "assignee": "user-1", "checklist": []},
            headers=ws_headers("user-1", DEMO_WORKSPACE_ID),
        )
        # The socket is subscribed to `other`, so nothing from the demo workspace
        # should arrive. Sending a task into `other` proves the socket is live.
        client.post(
            "/task/",
            json={"title": "Other task", "assignee": "user-1", "checklist": []},
            headers=ws_headers("user-1", other),
        )
        first = socket_other.receive_json()
        assert first["event"] == "TASK_CREATED"
        assert first["data"]["title"] == "Other task"


def test_dev_token_is_refused_to_a_non_loopback_client():
    from starlette.requests import Request

    from app.api import auth as auth_module

    class FakeClient:
        host = "203.0.113.9"

    # Build a request whose client host is a public address.
    scope = {"type": "http", "client": ("203.0.113.9", 12345), "headers": [], "method": "POST", "path": "/auth/dev-token"}
    with pytest.raises(Exception) as exc:
        auth_module.dev_token(auth_module.DevTokenRequest(user_id="user-1"), Request(scope))
    assert "loopback" in str(exc.value)


def test_dev_token_is_not_offered_in_supabase_mode(monkeypatch):
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "supabase")
    response = client.post("/auth/dev-token", json={"user_id": "user-1"})
    assert response.status_code == 404
