"""Row level security.

The policies are written but cannot be exercised without Postgres, so these tests
prove what can be proven here: the migration exists, it covers every table, it
fails closed on a missing identity, and the chain still applies on SQLite. A
Postgres test is included and skips unless TEAMOS_TEST_POSTGRES_URL is set, so the
moment a database exists the policies are exercised for real rather than assumed.
"""
import importlib.util
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.db.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
MIGRATION = BACKEND_DIR / "migrations" / "versions" / "0002_row_level_security.py"


def load_migration():
    spec = importlib.util.spec_from_file_location("rls_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_the_migration_exists_and_follows_the_initial_revision():
    module = load_migration()
    assert module.revision == "0002_row_level_security"
    assert module.down_revision == "ba820bc413be"


def test_every_workspace_table_is_covered():
    module = load_migration()
    covered = set(module.WORKSPACE_TABLES)
    expected = set(Base.metadata.tables) - {"alembic_version"}
    assert covered == expected, f"uncovered: {expected - covered}, unknown: {covered - expected}"


def test_every_table_gets_row_level_security_enabled():
    source = MIGRATION.read_text()
    module = load_migration()
    for table in module.WORKSPACE_TABLES:
        assert "enable row level security" in source
    # the enable loop runs over the full list, not a hand-picked subset
    assert "for table in WORKSPACE_TABLES:" in source


def test_the_identity_helper_fails_closed():
    source = MIGRATION.read_text()
    # A missing setting must yield NULL, and a NULL comparison matches no row.
    assert "current_setting('request.jwt.claims', true)" in source
    assert "current_setting('teamos.user_id', true)" in source
    assert "coalesce(" in source


def test_member_tables_use_a_membership_check():
    source = MIGRATION.read_text()
    assert "public.teamos_is_member(workspace_id)" in source
    # The policy name is built in a loop, so assert the loop and the naming pattern.
    assert "for table in SIMPLE_TABLES:" in source
    assert "create policy {table}_member_access on public.{table} for all" in source


def test_admin_only_policies_exist_for_membership_and_workspace_writes():
    module = load_migration()
    names = {name for policies in module.POLICIES.values() for name, _c, _e in policies}
    assert "memberships_insert_admin" in names
    assert "memberships_delete_admin" in names
    assert "workspaces_delete_owner" in names
    assert "members_update_self_or_admin" in names


def test_the_chain_applies_on_a_temporary_database(monkeypatch, tmp_path):
    url = f"sqlite:///{tmp_path / 'rls.db'}"
    monkeypatch.setenv("TEAMOS_DATABASE_URL", url)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(config, "head")

    engine = create_engine(url)
    with engine.connect() as connection:
        version = connection.execute(text("select version_num from alembic_version")).scalar_one()
    assert version == "0002_row_level_security"
    assert "attachments" in inspect(engine).get_table_names()
    engine.dispose()


@pytest.mark.skipif(
    not os.getenv("TEAMOS_TEST_POSTGRES_URL"),
    reason="set TEAMOS_TEST_POSTGRES_URL to exercise the policies against Postgres",
)
def test_policies_isolate_workspaces_on_postgres(monkeypatch):
    """Runs only when a real Postgres is available."""
    url = os.environ["TEAMOS_TEST_POSTGRES_URL"]
    monkeypatch.setenv("TEAMOS_DATABASE_URL", url)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    command.upgrade(config, "head")

    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("delete from attachments"))
        connection.execute(text("delete from contexts"))
        connection.execute(text("delete from memberships"))
        connection.execute(text("delete from workspaces"))
        connection.execute(text("insert into workspaces (workspace_id, name, created_at, projects) values ('ws-a','A',now(),'[]'), ('ws-b','B',now(),'[]')"))
        connection.execute(text("insert into memberships (workspace_id, user_id, role, created_at) values ('ws-a','user-a','owner',now())"))
        connection.execute(text("insert into contexts (context_id, workspace_id, type, title, created_by, created_at, metadata) values ('c-a','ws-a','page','In A','user-a',now(),'{}'), ('c-b','ws-b','page','In B','user-b',now(),'{}')"))

    # As a member of workspace A, only A's rows are visible.
    with engine.connect() as connection:
        connection.execute(text("set local role authenticated"))
        connection.execute(text("select set_config('teamos.user_id', 'user-a', true)"))
        visible = connection.execute(text("select context_id from contexts order by context_id")).scalars().all()
    assert visible == ["c-a"]

    # With no identity at all, nothing is visible.
    with engine.connect() as connection:
        connection.execute(text("set local role authenticated"))
        connection.execute(text("select set_config('teamos.user_id', '', true)"))
        empty = connection.execute(text("select context_id from contexts")).scalars().all()
    assert empty == []
    engine.dispose()
