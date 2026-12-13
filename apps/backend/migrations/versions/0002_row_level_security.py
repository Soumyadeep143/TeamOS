"""Row level security for every workspace-scoped table.

Written for Postgres and skipped on other dialects so the migration chain still
applies in the test suite's temporary database. Each policy answers one question:
is the caller a member of the workspace this row belongs to?

Identity comes from `request.jwt.claims`, which Supabase sets on every proxied
request, falling back to a `teamos.user_id` setting for a direct connection. Both
are read with current_setting(..., true), so a missing setting yields NULL and
matches nothing: the policies fail closed.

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

POLICIES = {
    "workspaces": [
        ("workspaces_select_member", "select", "public.teamos_is_member(workspace_id)"),
        ("workspaces_update_admin", "update", "public.teamos_is_admin(workspace_id)"),
        ("workspaces_delete_owner", "delete",
         "exists (select 1 from public.memberships m where m.workspace_id = workspaces.workspace_id "
         "and m.user_id = public.teamos_current_user_id() and m.role = 'owner')"),
    ],
    "memberships": [
        ("memberships_select_member", "select",
         "public.teamos_is_member(workspace_id) or user_id = public.teamos_current_user_id()"),
        ("memberships_insert_admin", "insert", "public.teamos_is_admin(workspace_id)"),
        ("memberships_delete_admin", "delete", "public.teamos_is_admin(workspace_id)"),
    ],
    "members": [
        ("members_select_member", "select", "public.teamos_is_member(workspace_id)"),
        ("members_update_self_or_admin", "update",
         "public.teamos_is_member(workspace_id) and "
         "(user_id = public.teamos_current_user_id() or public.teamos_is_admin(workspace_id))"),
    ],
}

SIMPLE_TABLES = ("tasks", "contexts", "notifications", "attachments")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        # SQLite has no row level security; the API's own checks are what the
        # test suite exercises.
        return

    op.execute(HELPERS)

    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} enable row level security")

    for table, policies in POLICIES.items():
        for name, command, expression in policies:
            with_check = f" with check ({expression})" if command in ("insert", "update") else ""
            op.execute(
                f"create policy {name} on public.{table} for {command} "
                f"using ({expression}){with_check}"
            )

    for table in SIMPLE_TABLES:
        op.execute(
            f"create policy {table}_member_access on public.{table} for all "
            "using (public.teamos_is_member(workspace_id)) "
            "with check (public.teamos_is_member(workspace_id))"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} disable row level security")
    for table, policies in POLICIES.items():
        for name, _command, _expression in policies:
            op.execute(f"drop policy if exists {name} on public.{table}")
    for table in SIMPLE_TABLES:
        op.execute(f"drop policy if exists {table}_member_access on public.{table}")
    op.execute("drop function if exists public.teamos_is_admin(text)")
    op.execute("drop function if exists public.teamos_is_member(text)")
    op.execute("drop function if exists public.teamos_current_user_id()")
