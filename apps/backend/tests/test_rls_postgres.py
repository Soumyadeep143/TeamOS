"""Row level security against a real Postgres.

`tests/test_rls.py` checks the shape of the migration on SQLite, where row level
security does not exist. This module runs the migration against a real Postgres and
then attacks it, because that is the only way to know a USING clause is legal, a
policy actually filters rows, and anon is refused.

Two ways to point it at a database, in this order:

1. TEAMOS_TEST_DATABASE_URL: a Postgres URL for an empty database. Nothing in this
   module drops or truncates tables, but it does create them, so point it at a
   scratch database, never at Supabase.
2. Otherwise the `pgserver` package starts a throwaway cluster in a temporary
   directory. That is a real Postgres server, not a mock; if the package is missing
   the test fails with an instruction rather than skipping, because a skipped
   security test reads as a passing one.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]

WORKSPACE_TABLES = {
    "workspaces": 3,
    "memberships": 3,
    "members": 2,
    "tasks": 1,
    "contexts": 1,
    "notifications": 1,
    "attachments": 1,
}

SCOPED_TABLES = list(WORKSPACE_TABLES)


def _start_pgserver(tmp_root: Path) -> str:
    try:
        import pgserver
    except ImportError as error:  # pragma: no cover - environment problem, not logic
        raise RuntimeError(
            "No Postgres for the RLS tests. Either set TEAMOS_TEST_DATABASE_URL to an "
            "empty scratch database, or install the bundled server with "
            "`pip install pgserver`."
        ) from error

    pgdata = tmp_root / "pgdata"
    pgdata.mkdir(parents=True, exist_ok=True)
    server = pgserver.get_server(str(pgdata))
    return server.get_uri()


def _to_sqlalchemy_url(uri: str) -> str:
    if uri.startswith("postgresql+psycopg://"):
        return uri
    if uri.startswith("postgresql://"):
        return "postgresql+psycopg://" + uri[len("postgresql://"):]
    return uri


@pytest.fixture(scope="module")
def postgres_url():
    configured = os.getenv("TEAMOS_TEST_DATABASE_URL", "").strip()
    if configured:
        yield configured
        return

    tmp_root = Path(tempfile.mkdtemp(prefix="teamos-rls-"))
    try:
        yield _start_pgserver(tmp_root)
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)


@pytest.fixture(scope="module")
def migrated(postgres_url):
    """Run the real migration chain against the real database."""
    env = dict(os.environ)
    env["TEAMOS_DATABASE_URL"] = _to_sqlalchemy_url(postgres_url)
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "alembic upgrade head failed against Postgres:\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    return postgres_url


def connect(url: str, user: str | None = None, password: str | None = None):
    import psycopg

    kwargs = {}
    if user:
        kwargs["user"] = user
        kwargs["password"] = password or ""
    connection = psycopg.connect(url.replace("postgresql+psycopg://", "postgresql://"), **kwargs)
    connection.autocommit = True
    return connection


def test_migration_applies_and_enables_rls_on_every_table(migrated):
    with connect(migrated) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            select c.relname, c.relrowsecurity, count(p.polname)
              from pg_class c
              join pg_namespace n on n.oid = c.relnamespace
              left join pg_policy p on p.polrelid = c.oid
             where n.nspname = 'public' and c.relname = any(%s)
             group by 1, 2
             order by 1
            """,
            (SCOPED_TABLES,),
        )
        rows = cursor.fetchall()

    found = {name: (enabled, count) for name, enabled, count in rows}
    assert set(found) == set(WORKSPACE_TABLES), f"tables missing from the database: {found}"
    for table, expected_policies in WORKSPACE_TABLES.items():
        enabled, count = found[table]
        assert enabled is True, f"{table} does not have row level security enabled"
        assert count == expected_policies, f"{table} has {count} policies, expected {expected_policies}"


def test_insert_policy_carries_only_a_with_check(migrated):
    """Postgres rejects USING on an INSERT policy; that is what used to break this."""
    with connect(migrated) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            select polname, polcmd, pg_get_expr(polqual, polrelid) as using_expression,
                   pg_get_expr(polwithcheck, polrelid) as check_expression
              from pg_policy p
              join pg_class c on c.oid = p.polrelid
             where c.relname = 'memberships'
            """
        )
        policies = {name: (command, using, check) for name, command, using, check in cursor.fetchall()}

    insert_command, using, check = policies["memberships_insert_admin"]
    assert insert_command == "a", "memberships_insert_admin should be an INSERT policy"
    assert using is None, f"INSERT policy has a USING expression: {using}"
    assert check and "teamos_is_admin" in check, f"INSERT policy has no WITH CHECK: {check}"


def test_anon_is_refused_before_row_level_security(migrated):
    """The privilege layer, not a policy, is what stops an unauthenticated caller."""
    with connect(migrated) as connection, connection.cursor() as cursor:
        for table in SCOPED_TABLES:
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                cursor.execute("select has_table_privilege('anon', %s, %s)", (f"public.{table}", privilege))
                granted = cursor.fetchone()[0]
                assert granted is False, f"anon still holds {privilege} on {table}"


def test_authenticated_holds_dml_on_every_scoped_table(migrated):
    with connect(migrated) as connection, connection.cursor() as cursor:
        for table in SCOPED_TABLES:
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                cursor.execute(
                    "select has_table_privilege('authenticated', %s, %s)",
                    (f"public.{table}", privilege),
                )
                assert cursor.fetchone()[0] is True, f"authenticated lacks {privilege} on {table}"


@pytest.fixture(scope="module")
def seeded(migrated):
    """Two workspaces, two users, one task each, and a role that is not the owner."""
    with connect(migrated) as connection, connection.cursor() as cursor:
        database = connection.info.dbname
        cursor.execute("drop role if exists teamos_rls_member")
        cursor.execute("create role teamos_rls_member login password 'rls-test'")
        cursor.execute("grant authenticated to teamos_rls_member")
        cursor.execute(f"grant connect on database {database} to teamos_rls_member")

        cursor.execute(
            "insert into workspaces (workspace_id, name, created_at, projects) values "
            "('ws-a', 'Workspace A', now(), '[]'), ('ws-b', 'Workspace B', now(), '[]')"
        )
        cursor.execute(
            "insert into memberships (workspace_id, user_id, role, created_at) values "
            "('ws-a', 'alice', 'owner', now()), ('ws-b', 'bob', 'owner', now())"
        )
        cursor.execute(
            "insert into tasks (task_id, workspace_id, title, status, progress, checklist, created_at) values "
            "('task-a', 'ws-a', 'Task in A', 'todo', 0, '[]', now()), "
            "('task-b', 'ws-b', 'Task in B', 'todo', 0, '[]', now())"
        )
        cursor.execute(
            "insert into contexts (context_id, workspace_id, type, title, created_by, created_at, metadata) values "
            "('ctx-a', 'ws-a', 'page', 'Context in A', 'alice', now(), '{}'), "
            "('ctx-b', 'ws-b', 'page', 'Context in B', 'bob', now(), '{}')"
        )
    yield migrated
    with connect(migrated) as connection, connection.cursor() as cursor:
        cursor.execute("delete from tasks where task_id in ('task-a', 'task-b')")
        cursor.execute("delete from contexts where context_id in ('ctx-a', 'ctx-b')")
        cursor.execute("delete from memberships where workspace_id in ('ws-a', 'ws-b')")
        cursor.execute("delete from workspaces where workspace_id in ('ws-a', 'ws-b')")
        database = connection.info.dbname
        cursor.execute(f"revoke connect on database {database} from teamos_rls_member")
        cursor.execute("drop owned by teamos_rls_member")
        cursor.execute("drop role if exists teamos_rls_member")


def _as(connection, subject: str):
    connection.execute("select set_config('request.jwt.claims', %s, false)", (f'{{"sub": "{subject}"}}',))
    connection.execute("select set_config('teamos.user_id', '', false)")


def test_member_of_a_sees_only_a(seeded):
    import psycopg

    with psycopg.connect(seeded.replace("postgresql+psycopg://", "postgresql://"),
                         user="teamos_rls_member", password="rls-test") as connection:
        connection.autocommit = True
        _as(connection, "alice")

        tasks = connection.execute("select task_id, workspace_id from tasks order by task_id").fetchall()
        assert tasks == [("task-a", "ws-a")], f"alice saw {tasks}"

        workspaces = connection.execute("select workspace_id from workspaces order by workspace_id").fetchall()
        assert workspaces == [("ws-a",)], f"alice saw workspaces {workspaces}"

        contexts = connection.execute("select context_id from contexts order by context_id").fetchall()
        assert contexts == [("ctx-a",)], f"alice saw contexts {contexts}"

        memberships = connection.execute("select workspace_id, user_id from memberships").fetchall()
        assert memberships == [("ws-a", "alice")], f"alice saw membership rows {memberships}"

        with pytest.raises(psycopg.errors.InsufficientPrivilege) as refusal:
            connection.execute(
                "insert into tasks (task_id, workspace_id, title, status, progress, checklist, created_at) "
                "values ('task-x', 'ws-b', 'Injected', 'todo', 0, '[]', now())"
            )
        assert "row-level security" in str(refusal.value).lower(), str(refusal.value)

        count_b = connection.execute("select count(*) from tasks where workspace_id = 'ws-b'").fetchone()[0]
        assert count_b == 0


def test_no_identity_sees_nothing(seeded):
    import psycopg

    with psycopg.connect(seeded.replace("postgresql+psycopg://", "postgresql://"),
                         user="teamos_rls_member", password="rls-test") as connection:
        connection.autocommit = True
        connection.execute("select set_config('request.jwt.claims', '', false)")
        connection.execute("select set_config('teamos.user_id', '', false)")
        assert connection.execute("select count(*) from tasks").fetchone()[0] == 0
        assert connection.execute("select count(*) from workspaces").fetchone()[0] == 0
