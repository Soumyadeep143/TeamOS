"""Row level security for API keys.

A key's hash is a credential: only an admin of its workspace may read the list, and nobody may
read it across workspaces. The secret itself is never stored, so the worst a leaked row gives is a
prefix and a hash.

Revision ID: 0010_api_keys_rls
Revises: 0009_api_keys
"""
from alembic import op

revision = "0010_api_keys_rls"
down_revision = "0009_api_keys"
branch_labels = None
depends_on = None

WORKSPACE_TABLES = ("api_keys",)

GRANTS = """
grant select, insert, update, delete on public.api_keys to authenticated;
revoke all on public.api_keys from anon;
"""

ADMIN = "public.teamos_is_admin(workspace_id)"

POLICIES = (
    ("api_keys_select_admin", "select", ADMIN, None),
    ("api_keys_insert_admin", "insert", None, ADMIN),
    ("api_keys_update_admin", "update", ADMIN, ADMIN),
    ("api_keys_delete_admin", "delete", ADMIN, None),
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
        op.execute(f"drop policy if exists {name} on public.api_keys")
        op.execute(f"create policy {name} on public.api_keys for {command}{clause}")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for name, _c, _u, _k in POLICIES:
        op.execute(f"drop policy if exists {name} on public.api_keys")
    op.execute("alter table public.api_keys disable row level security")
