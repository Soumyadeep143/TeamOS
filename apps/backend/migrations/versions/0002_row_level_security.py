"""Row level security for every workspace-scoped table.

Written for Postgres and skipped on other dialects so the migration chain still
applies in the test suite's temporary SQLite database. Each policy answers one
question: is the caller a member of the workspace this row belongs to?

Identity comes from `request.jwt.claims`, which Supabase sets on every proxied
request, falling back to a `teamos.user_id` setting for a direct connection. Both
are read with current_setting(..., true), so a missing setting yields NULL and
matches nothing: the policies fail closed.

Two things this deliberately does not do:

- It does not FORCE row level security. FORCE would apply the policies to the
  backend's own connection, which is the table owner, and break it.
- It does not grant anything to `anon`. Supabase's default privileges grant anon
  full DML on every new table in `public`; this migration revokes that, on the
  existing tables and on the default privileges for future ones, so an
  unauthenticated caller is refused at the privilege layer before RLS is consulted.
  Do not add an anon grant to a later migration.

Revision ID: 0002_row_level_security
Revises: ba820bc413be
"""
from alembic import op

revision = "0002_row_level_security"
down_revision = "ba820bc413be"
branch_labels = None
depends_on = None

WORKSPACE_TABLES = (
    "workspaces",
    "memberships",
    "members",
    "tasks",
    "contexts",
    "notifications",
    "attachments",
)

HELPERS = """
create or replace function public.teamos_current_user_id() returns text
language sql stable as $$
  select coalesce(
    nullif(current_setting('request.jwt.claims', true), '')::json ->> 'sub',
    nullif(current_setting('teamos.user_id', true), '')
  )
$$;

create or replace function public.teamos_is_member(workspace text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.memberships m
    where m.workspace_id = workspace
      and m.user_id = public.teamos_current_user_id()
  )
$$;

create or replace function public.teamos_is_admin(workspace text) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.memberships m
    where m.workspace_id = workspace
      and m.user_id = public.teamos_current_user_id()
      and m.role in ('owner', 'admin')
  )
$$;
"""

# Supabase already has the `anon` and `authenticated` roles. A plain Postgres does
# not, so they are created when missing; on Supabase this block is a no-op.
ROLES = """
do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'anon') then
    create role anon nologin;
  end if;
end
$$;
"""

PRIVILEGES = """
grant usage on schema public to authenticated;
grant select, insert, update, delete on
    public.workspaces, public.memberships, public.members, public.tasks,
    public.contexts, public.notifications, public.attachments
  to authenticated;
revoke all on all tables in schema public from anon;
"""

# `alter default privileges` applies to one grantor role. On Supabase that is
# postgres; on a plain Postgres it is whoever runs the migration. Both are covered,
# and a role that does not exist is skipped rather than failing the migration.
DEFAULT_PRIVILEGES = """
do $$
declare
  grantor text;
begin
  foreach grantor in array array['postgres', current_user] loop
    if exists (select 1 from pg_roles where rolname = grantor) then
      begin
        execute format(
          'alter default privileges for role %I in schema public revoke all on tables from anon',
          grantor
        );
      exception when insufficient_privilege then
        raise notice 'could not revoke default privileges for %', grantor;
      end;
    end if;
  end loop;
end
$$;
"""

OWNER_DELETE = (
    "exists (select 1 from public.memberships m where m.workspace_id = workspaces.workspace_id "
    "and m.user_id = public.teamos_current_user_id() and m.role = 'owner')"
)

SELF_OR_ADMIN = (
    "public.teamos_is_member(workspace_id) and "
    "(user_id = public.teamos_current_user_id() or public.teamos_is_admin(workspace_id))"
)

# (name, command, using expression or None, with-check expression or None).
# INSERT policies take only WITH CHECK: Postgres rejects a USING clause on INSERT,
# which is what used to break this migration on a real database.
POLICIES = {
    "workspaces": [
        ("workspaces_select_member", "select", "public.teamos_is_member(workspace_id)", None),
        ("workspaces_update_admin", "update", "public.teamos_is_admin(workspace_id)",
         "public.teamos_is_admin(workspace_id)"),
        ("workspaces_delete_owner", "delete", OWNER_DELETE, None),
    ],
    "memberships": [
        ("memberships_select_member", "select",
         "public.teamos_is_member(workspace_id) or user_id = public.teamos_current_user_id()", None),
        ("memberships_insert_admin", "insert", None, "public.teamos_is_admin(workspace_id)"),
        ("memberships_delete_admin", "delete", "public.teamos_is_admin(workspace_id)", None),
    ],
    "members": [
        ("members_select_member", "select", "public.teamos_is_member(workspace_id)", None),
        ("members_update_self_or_admin", "update", SELF_OR_ADMIN, SELF_OR_ADMIN),
    ],
}

SIMPLE_TABLES = ("tasks", "contexts", "notifications", "attachments")


def _create_policy(table: str, name: str, command: str, using, check) -> None:
    clause = ""
    if using:
        clause += f" using ({using})"
    if check:
        clause += f" with check ({check})"
    op.execute(f"drop policy if exists {name} on public.{table}")
    op.execute(f"create policy {name} on public.{table} for {command}{clause}")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        # SQLite has no row level security; the API's own checks are what the
        # SQLite test suite exercises. tests/test_rls_postgres.py runs this
        # migration against a real Postgres.
        return

    op.execute(ROLES)
    op.execute(HELPERS)
    op.execute(PRIVILEGES)
    op.execute(DEFAULT_PRIVILEGES)

    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} enable row level security")

    for table, policies in POLICIES.items():
        for name, command, using, check in policies:
            _create_policy(table, name, command, using, check)

    for table in SIMPLE_TABLES:
        _create_policy(
            table,
            f"{table}_member_access",
            "all",
            "public.teamos_is_member(workspace_id)",
            "public.teamos_is_member(workspace_id)",
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} disable row level security")
    for table, policies in POLICIES.items():
        for name, _command, _using, _check in policies:
            op.execute(f"drop policy if exists {name} on public.{table}")
    for table in SIMPLE_TABLES:
        op.execute(f"drop policy if exists {table}_member_access on public.{table}")
    op.execute("drop function if exists public.teamos_is_admin(text)")
    op.execute("drop function if exists public.teamos_is_member(text)")
    op.execute("drop function if exists public.teamos_current_user_id()")
