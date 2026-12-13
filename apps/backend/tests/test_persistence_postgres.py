"""Persistence to a real Postgres, including a restart.

The in-memory store is the API's working set; when `TEAMOS_DATABASE_URL` is set every
mutation is also written to Postgres and the store is loaded from it at startup. This
module proves that against a real database: create through the API, then load the store
again the way a restart does, and check the workspace, its membership, its task and its
shared context are all still there.

It runs a real Postgres through `pgserver` when no database is configured, and fails
with an instruction rather than skipping if neither is available.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _to_sqlalchemy_url(uri: str) -> str:
    if uri.startswith("postgresql+psycopg://"):
        return uri
    if uri.startswith("postgresql://"):
        return "postgresql+psycopg://" + uri[len("postgresql://"):]
    return uri


@pytest.fixture(scope="module")
def database_url():
    configured = os.getenv("TEAMOS_TEST_DATABASE_URL", "").strip()
    if configured:
        yield _to_sqlalchemy_url(configured)
        return
    try:
        import pgserver
    except ImportError as error:  # pragma: no cover - environment problem
        raise RuntimeError(
            "No Postgres for the persistence tests. Set TEAMOS_TEST_DATABASE_URL to a "
            "scratch database, or install the bundled server with `pip install pgserver`."
        ) from error
    root = Path(tempfile.mkdtemp(prefix="teamos-persist-"))
    try:
        pgdata = root / "pgdata"
        pgdata.mkdir(parents=True, exist_ok=True)
        server = pgserver.get_server(str(pgdata))
        yield _to_sqlalchemy_url(server.get_uri())
    finally:
        shutil.rmtree(root, ignore_errors=True)


@pytest.fixture(scope="module")
def migrated(database_url):
    env = dict(os.environ)
    env["TEAMOS_DATABASE_URL"] = database_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    return database_url


@pytest.fixture()
def app_with_database(migrated, monkeypatch):
    """A TestClient whose app writes through to the real database."""
    monkeypatch.setenv("TEAMOS_DATABASE_URL", migrated)
    monkeypatch.setenv("TEAMOS_AUTH_MODE", "local")
    monkeypatch.setenv("TEAMOS_JWT_SECRET", "persistence-test-secret")

    from app.db.session import reset_for_tests

    reset_for_tests()
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        yield client
    reset_for_tests()


def _headers(user_id="user-persist"):
    from app.core.security import issue_local_token

    return {"Authorization": f"Bearer {issue_local_token(user_id)}"}


def test_a_created_workspace_survives_a_reload(app_with_database):
    from app.core.store import db

    client = app_with_database
    headers = _headers()
    created = client.post(
        "/workspace/create",
        headers=headers,
        json={"name": "Persistence proof", "description": "written through to Postgres"},
    )
    assert created.status_code in (200, 201), created.text
    workspace_id = created.json()["workspace_id"]
    workspace_headers = {**headers, "X-Workspace-Id": workspace_id}

    task = client.post(
        "/task/",
        headers=workspace_headers,
        json={"title": "Survive the restart", "assignee": "user-persist", "checklist": []},
    )
    assert task.status_code in (200, 201), task.text

    share = client.post(
        "/context/share",
        headers=workspace_headers,
        json={"type": "note", "title": "Written before the reload", "url": "", "summary": "proof"},
    )
    assert share.status_code in (200, 201), share.text

    # A restart: drop everything held in memory and load it back from Postgres.
    from app.db import persistence

    db.workspaces.clear()
    db.members.clear()
    db.tasks.clear()
    db.contexts.clear()
    db.notifications.clear()
    db.memberships.clear()
    assert db.workspaces == {}

    loaded = persistence.load_into(db)
    assert loaded >= 1
    assert workspace_id in db.workspaces
    assert db.memberships[workspace_id]["user-persist"] == "owner"
    assert any(t["title"] == "Survive the restart" for t in db.tasks.values())
    assert any(c["title"] == "Written before the reload" for c in db.contexts.values())


def test_the_reload_is_what_a_fresh_process_would_see(migrated):
    """A second interpreter, same database, loads the workspace that the first wrote."""
    script = """
import os, sys
sys.path.insert(0, os.getcwd())
from app.core.store import MemoryStore
from app.db import persistence

store = MemoryStore()
store.workspaces.clear(); store.members.clear(); store.tasks.clear()
store.contexts.clear(); store.notifications.clear(); store.memberships.clear()
loaded = persistence.load_into(store)
titles = sorted(t["title"] for t in store.tasks.values())
print(loaded, "|", ";".join(titles))
"""
    env = dict(os.environ)
    env["TEAMOS_DATABASE_URL"] = migrated
    result = subprocess.run(
        [sys.executable, "-c", script], cwd=BACKEND_ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    loaded, titles = result.stdout.strip().split("|")
    assert int(loaded) >= 1, result.stdout
    assert "Survive the restart" in titles, result.stdout


def test_without_a_database_every_persistence_call_is_a_no_op(monkeypatch):
    """The test suite and a database-less deployment behave exactly as before."""
    monkeypatch.delenv("TEAMOS_DATABASE_URL", raising=False)

    from app.core.store import db
    from app.db import persistence
    from app.db.session import reset_for_tests

    reset_for_tests()
    before = len(db.workspaces)
    assert persistence.load_into(db) == 0
    persistence.save_task({"task_id": "x", "workspace_id": "y", "title": "no-op"})
    persistence.save_context({"context_id": "x", "workspace_id": "y", "title": "no-op"})
    persistence.delete_context("x")
    assert len(db.workspaces) == before
