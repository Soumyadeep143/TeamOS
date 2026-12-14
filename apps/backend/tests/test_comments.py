"""Comments on tasks, and the activity feed that records them."""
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


def _task(client, headers=None):
    response = client.post(
        "/task/",
        headers=headers or ws_headers(),
        json={"title": "Comment target", "assignee": "user-1", "checklist": []},
    )
    assert response.status_code in (200, 201), response.text
    return response.json()["task_id"]


def test_a_comment_can_be_added_and_listed(client):
    task_id = _task(client)
    created = client.post(f"/task/{task_id}/comments", headers=ws_headers(), json={"body": "Looks good to me"})
    assert created.status_code == 201, created.text
    assert created.json()["author_id"] == "user-1"

    listed = client.get(f"/task/{task_id}/comments", headers=ws_headers())
    assert listed.status_code == 200
    body = listed.json()
    assert body["count"] == 1
    assert body["comments"][0]["body"] == "Looks good to me"


def test_comments_keep_the_order_they_were_written(client):
    task_id = _task(client)
    for text in ("first", "second", "third"):
        client.post(f"/task/{task_id}/comments", headers=ws_headers(), json={"body": text})
    listed = client.get(f"/task/{task_id}/comments", headers=ws_headers()).json()
    assert [c["body"] for c in listed["comments"]] == ["first", "second", "third"]


def test_an_empty_comment_is_refused(client):
    task_id = _task(client)
    assert client.post(f"/task/{task_id}/comments", headers=ws_headers(), json={"body": "   "}).status_code in (400, 422)


def test_an_over_long_comment_is_refused(client):
    task_id = _task(client)
    response = client.post(f"/task/{task_id}/comments", headers=ws_headers(), json={"body": "x" * 2001})
    assert response.status_code in (413, 422)


def test_a_comment_on_another_workspaces_task_is_refused(client):
    other_headers = ws_headers("user-9")
    created = client.post("/workspace/create", headers=other_headers, json={"name": "Other", "description": "x"})
    other_ws = created.json()["workspace_id"]
    task_id = _task(client, headers={**other_headers, "X-Workspace-Id": other_ws})

    response = client.post(f"/task/{task_id}/comments", headers=ws_headers("user-2"), json={"body": "intruding"})
    assert response.status_code in (403, 404)
    listed = client.get(f"/task/{task_id}/comments", headers={**other_headers, "X-Workspace-Id": other_ws})
    assert listed.json()["count"] == 0


def test_only_the_author_or_an_admin_can_delete_a_comment(client):
    task_id = _task(client)
    created = client.post(f"/task/{task_id}/comments", headers=ws_headers("user-1"), json={"body": "mine"})
    comment_id = created.json()["comment_id"]

    assert client.delete(f"/comment/{comment_id}", headers=ws_headers("user-2")).status_code == 403
    assert client.delete(f"/comment/{comment_id}", headers=ws_headers("user-1")).status_code == 204
    assert client.get(f"/task/{task_id}/comments", headers=ws_headers()).json()["count"] == 0


def test_the_activity_feed_records_the_comment(client):
    task_id = _task(client)
    client.post(f"/task/{task_id}/comments", headers=ws_headers(), json={"body": "noted"})

    feed = client.get("/activity/", headers=ws_headers())
    assert feed.status_code == 200
    records = feed.json()["records"]
    assert any(r["action"] == "comment.created" and r["actor"] == "user-1" for r in records)


def test_a_member_can_read_the_activity_feed_but_not_the_audit_log(client):
    assert client.get("/activity/", headers=ws_headers("user-2")).status_code == 200
    assert client.get("/audit/", headers=ws_headers("user-2")).status_code == 403


def test_the_activity_feed_does_not_cross_workspaces(client):
    other_headers = ws_headers("user-9")
    created = client.post("/workspace/create", headers=other_headers, json={"name": "Quiet", "description": "x"})
    other_ws = created.json()["workspace_id"]
    task_id = _task(client, headers={**other_headers, "X-Workspace-Id": other_ws})
    client.post(
        f"/task/{task_id}/comments", headers={**other_headers, "X-Workspace-Id": other_ws}, json={"body": "private"}
    )

    mine = client.get("/activity/", headers=ws_headers()).json()["records"]
    assert all(r["workspace_id"] == "demo-workspace-123" for r in mine)
