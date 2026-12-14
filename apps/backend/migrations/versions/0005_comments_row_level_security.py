"""Row level security for the comments table.

Comments arrived after the RLS migration, so they need the same treatment the other
workspace-scoped tables got: policies keyed on membership, plus the grant for
`authenticated` and the revocation from `anon`. The test that caught this is
`tests/test_rls.py::test_every_workspace_table_is_covered`, which compares every mapped
table against the tables some migration covers; a new table without policies fails it.

Authorisation for a comment follows the shared item rule: any member of the workspace may
read it, its author or an admin may change or remove it.

Revision ID: 0005_comments_row_level_security
Revises: 0004_task_comments
"""
from alembic import op

revision = "0005_comments_row_level_security"
down_revision = "0004_task_comments"
branch_labels = None
depends_on = None

WORKSPACE_TABLES = ("comments",)

GRANTS = """
grant select, insert, update, delete on public.comments to authenticated;
revoke all on public.comments from anon;
"""

POLICIES = (
    ("comments_select_member", "select", "public.teamos_is_member(workspace_id)", None),
    (
        "comments_insert_member",
        "insert",
        None,
        "public.teamos_is_member(workspace_id) and author_id = public.teamos_current_user_id()",
    ),
    (
        "comments_update_author_or_admin",
        "update",
        "author_id = public.teamos_current_user_id() or public.teamos_is_admin(workspace_id)",
        "author_id = public.teamos_current_user_id() or public.teamos_is_admin(workspace_id)",
    ),
    (
        "comments_delete_author_or_admin",
        "delete",
        "author_id = public.teamos_current_user_id() or public.teamos_is_admin(workspace_id)",
        None,
    ),
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        # SQLite has no row level security; tests/test_rls_postgres.py runs this on Postgres.
        return

    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} enable row level security")
    op.execute(GRANTS)

    for name, command, using, check in POLICIES:
        clause = ""
        if using:
            clause += f" using ({using})"
        if check:
            clause += f" with check ({check})"
        op.execute(f"drop policy if exists {name} on public.comments")
        op.execute(f"create policy {name} on public.comments for {command}{clause}")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for name, _command, _using, _check in POLICIES:
        op.execute(f"drop policy if exists {name} on public.comments")
    op.execute("alter table public.comments disable row level security")
