"""The defect that only appears with two backend instances.

Reads are served from the in-memory store loaded at start-up. With one instance that is
correct: every write goes through the same process, which updates its own memory and
Postgres together. With two, instance A's write lands in Postgres and in A's memory, and
instance B keeps serving its start-up snapshot until it restarts.

This module models instance B as a store snapshot taken before A's write, which is exactly
what B's memory is. The test asserts the visible behaviour a second instance should have,
and is marked xfail(strict=True) until reads come from the database: it fails today, and
the day it starts passing the strict marker fails instead, which is the signal to remove it.
"""
import copy

import pytest

from tests.test_persistence_postgres import database_url, migrated  # noqa: F401  (fixtures)


@pytest.fixture()
def two_instances(migrated, monkeypatch):
    monkeypatch.setenv("TEAMOS_DATABASE_URL", migrated)
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    monkeypatch.setenv("TEAMOS_JWT_SECRET", "multi-instance-test-secret")

    from app.db.session import reset_for_tests

    reset_for_tests()
    from fastapi.testclient import TestClient

    from app.core.store import db
    from app.main import app

    with TestClient(app) as client:
        yield client, db
    reset_for_tests()


def _headers(user_id="user-two"):
    from app.core.security import issue_local_token

    return {"Authorization": f"Bearer {issue_local_token(user_id)}"}


def _snapshot(store):
    return {
        name: copy.deepcopy(getattr(store, name))
        for name in ("workspaces", "members", "memberships", "tasks", "contexts", "notifications")
    }


def _restore(store, snapshot):
    for name, value in snapshot.items():
        setattr(store, name, value)


@pytest.mark.xfail(strict=True, reason="reads come from the in-memory snapshot, so a second instance is stale")
def test_a_second_instance_sees_a_task_written_by_the_first(two_instances):
    client, store = two_instances
    headers = _headers()
    created = client.post(
        "/workspace/create",
        headers=headers,
        json={"name": "Two instances", "description": "second instance visibility"},
    )
    assert created.status_code in (200, 201), created.text
    workspace_id = created.json()["workspace_id"]
    ws_headers = {**headers, "X-Workspace-Id": workspace_id}

    # Instance B starts here: this is its memory, taken before the write below.
    instance_b_memory = _snapshot(store)

    task = client.post(
        "/task/",
        headers=ws_headers,
        json={"title": "Written by instance A", "assignee": "user-two", "checklist": []},
    )
    assert task.status_code in (200, 201), task.text

    # Instance B is the one answering now, with the memory it loaded at start-up.
    _restore(store, instance_b_memory)

    listed = client.get("/task/", headers=ws_headers)
    assert listed.status_code == 200, listed.text
    titles = [row["title"] for row in listed.json()]
    assert "Written by instance A" in titles
