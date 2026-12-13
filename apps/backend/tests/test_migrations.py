"""The Postgres migration path.

The point of these tests is that the moment a database URL exists, `alembic
upgrade head` is a command, not a project. They apply the real migration to a
temporary database and check the result, and they compare the schema against the
in-memory store so the two cannot drift apart unnoticed.
"""
import os
import tempfile
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.orm import Session

from app.core.store import db
from app.db.models import Attachment, Base, Context, Member, Membership, Notification, Task, Workspace

BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def migrated_engine(monkeypatch):
    with tempfile.TemporaryDirectory() as tmp:
        url = f"sqlite:///{Path(tmp) / 'teamos.db'}"
        monkeypatch.setenv("TEAMOS_DATABASE_URL", url)
        config = Config(str(BACKEND_DIR / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
        command.upgrade(config, "head")
        engine = create_engine(url)
        yield engine
        engine.dispose()


def test_migration_creates_every_table(migrated_engine):
    tables = set(inspect(migrated_engine).get_table_names())
    assert {
        "workspaces",
        "memberships",
        "members",
        "tasks",
        "contexts",
        "notifications",
        "attachments",
        "alembic_version",
    } <= tables


def test_workspace_scoped_columns_exist(migrated_engine):
    inspector = inspect(migrated_engine)
    for table in ("memberships", "members", "tasks", "contexts", "notifications", "attachments"):
        columns = {column["name"] for column in inspector.get_columns(table)}
        assert "workspace_id" in columns, table
        assert any(index["column_names"] == ["workspace_id"] or "workspace_id" in index["column_names"]
                   for index in inspector.get_indexes(table)), f"{table} has no workspace_id index"


def test_membership_is_unique_per_workspace_and_user(migrated_engine):
    with Session(migrated_engine) as session:
        session.add(Workspace(workspace_id="ws-1", name="One", projects=[]))
        session.add(Membership(workspace_id="ws-1", user_id="user-1", role="owner"))
        session.commit()

        session.add(Membership(workspace_id="ws-1", user_id="user-1", role="member"))
        with pytest.raises(Exception):
            session.commit()
        session.rollback()


def test_a_full_record_round_trips(migrated_engine):
    with Session(migrated_engine) as session:
        session.add(Workspace(workspace_id="ws-1", name="One", projects=["sprint"]))
        session.add(Member(workspace_id="ws-1", user_id="user-1", display_name="Soumyadeep", availability=[]))
        session.add(Task(task_id="task-1", workspace_id="ws-1", title="Ship it", checklist=[{"title": "a", "completed": True}]))
        session.add(Context(context_id="ctx-1", workspace_id="ws-1", type="page", title="A page", created_by="user-1", metadata_json={"note": "x"}))
        session.add(Notification(notification_id="notif-1", workspace_id="ws-1", type="duplicate_found", message="hi", data={}))
        session.add(Attachment(attachment_id="att-1", workspace_id="ws-1", context_id="ctx-1", owner_id="user-1",
                               mime_type="image/png", byte_size=10, storage_path="/tmp/x.png", created_at=1.0, expires_at=2.0))
        session.commit()

        context = session.execute(select(Context).where(Context.workspace_id == "ws-1")).scalar_one()
        assert context.metadata_json == {"note": "x"}
        task = session.execute(select(Task).where(Task.task_id == "task-1")).scalar_one()
        assert task.checklist[0]["completed"] is True


def test_schema_matches_the_in_memory_store():
    """Guards against the store and the migration drifting apart."""
    def columns(model):
        return {column.name for column in model.__table__.columns} - {"id"}

    seeded = {
        Workspace: db.workspaces["demo-workspace-123"],
        Task: db.tasks["task-1"],
        Context: db.contexts["ctx-1"],
    }
    for model, record in seeded.items():
        record_keys = set(record.keys())
        model_columns = columns(model)
        # metadata is the column name in the store and metadata_json on the model
        if model is Context:
            model_columns = (model_columns - {"metadata_json"}) | {"metadata"}
        assert model_columns <= record_keys, f"{model.__tablename__} has columns the store does not fill: {model_columns - record_keys}"

    member = next(iter(db.members.values()))
    assert columns(Member) <= set(member.keys())
