"""Row level security: the shape of the migration.

These tests read the migration and run the chain on SQLite, so they hold without a
database: the revision graph, table coverage, the fail-closed identity helper, and
the policy set. They cannot prove a policy filters anything, because SQLite has no
row level security.

The behaviour is proven separately, against a real Postgres, in
`tests/test_rls_postgres.py`: the migration is applied there and then attacked as a
non-owner role. That module does not skip; it starts a bundled Postgres when no
database is configured.
"""
import importlib.util
import re
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.db.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
VERSIONS_DIR = BACKEND_DIR / "migrations" / "versions"
MIGRATION = VERSIONS_DIR / "0002_row_level_security.py"


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(f"migration_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_migration():
    return load_module(MIGRATION)


def test_the_migration_exists_and_follows_the_initial_revision():
    module = load_migration()
    assert module.revision == "0002_row_level_security"
    assert module.down_revision == "ba820bc413be"


def test_every_workspace_table_is_covered():
    """Every mapped table must be covered by some migration that gives it policies.

    The list moved from one migration to a set of them when `comments` arrived, so this
    reads them all rather than the first one. A new table with no policies still fails.
    """
    covered = set()
    # Every migration file, whatever it is called. A filename prefix once let 0010 opt out
    # of this check silently, so the rule is now "all of them" rather than a pattern.
    for path in sorted(
        p for p in VERSIONS_DIR.glob("*.py") if p.name != "__init__.py" and not p.name.startswith("_")
    ):
        module = load_module(path)
        covered |= set(getattr(module, "WORKSPACE_TABLES", ()))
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
    # The policy name and table are built in a loop, so assert the loop, the naming
    # pattern and the statement the helper emits.
    assert "for table in SIMPLE_TABLES:" in source
    assert 'f"{table}_member_access"' in source
    assert "create policy {name} on public.{table} for {command}" in source


def test_insert_policies_never_emit_a_using_clause():
    """Postgres allows only WITH CHECK on an INSERT policy; USING is a syntax error."""
    module = load_migration()
    for table, policies in module.POLICIES.items():
        for name, command, using, check in policies:
            if command == "insert":
                assert using is None, f"{table}.{name} is an INSERT policy with a USING expression"
                assert check, f"{table}.{name} is an INSERT policy without a WITH CHECK"


def test_admin_only_policies_exist_for_membership_and_workspace_writes():
    module = load_migration()
    names = {name for policies in module.POLICIES.values() for name, _c, _u, _w in policies}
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
    # The head moves as migrations are added, so it is derived rather than pinned: the revision no
    # other file names as its down_revision. Exactly one is expected, because two heads mean the
    # chain branched and a fresh database would apply only one of them.
    revisions, parents = set(), set()
    for path in (BACKEND_DIR / "migrations" / "versions").glob("*.py"):
        source = path.read_text()
        found = re.search(r'^revision = "([^"]+)"', source, re.MULTILINE)
        parent = re.search(r'^down_revision = "([^"]+)"', source, re.MULTILINE)
        if found:
            revisions.add(found.group(1))
        if parent:
            parents.add(parent.group(1))
    heads = revisions - parents
    assert len(heads) == 1, f"the migration chain has {len(heads)} heads: {sorted(heads)}"
    assert version == heads.pop()
    assert "attachments" in inspect(engine).get_table_names()
    engine.dispose()
