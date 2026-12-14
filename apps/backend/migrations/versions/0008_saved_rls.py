"""Row level security for saved items.

A saved item is a member's own, so the policies are narrower than the shared tables: you read,
insert and delete only your own rows, and an admin has no business reading another person's
collection. The coverage test demanded this before the table could ship.

Revision ID: 0008_saved_rls
Revises: 0007_saved_items
"""
from alembic import op

revision = "0008_saved_rls"
down_revision = "0007_saved_items"
branch_labels = None
depends_on = None

WORKSPACE_TABLES = ("saved_items",)

GRANTS = """
grant select, insert, update, delete on public.saved_items to authenticated;
revoke all on public.saved_items from anon;
"""

OWNER = "owner_id = public.teamos_current_user_id()"

POLICIES = (
    ("saved_items_select_owner", "select", OWNER, None),
    ("saved_items_insert_owner", "insert", None, OWNER + " and public.teamos_is_member(workspace_id)"),
    ("saved_items_delete_owner", "delete", OWNER, None),
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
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
        op.execute(f"drop policy if exists {name} on public.saved_items")
        op.execute(f"create policy {name} on public.saved_items for {command}{clause}")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for name, _c, _u, _k in POLICIES:
        op.execute(f"drop policy if exists {name} on public.saved_items")
    op.execute("alter table public.saved_items disable row level security")
