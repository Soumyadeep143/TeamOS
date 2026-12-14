"""Row level security for webhook endpoints and deliveries.

Admin-only on both, and for the endpoints that matters more than usual: the signing secret has to
be readable in order to sign a request, so it is stored as-is rather than hashed. Restricting the row
to workspace admins is what keeps that acceptable.

Revision ID: 0012_webhooks_rls
Revises: 0011_webhooks
"""
from alembic import op

revision = "0012_webhooks_rls"
down_revision = "0011_webhooks"
branch_labels = None
depends_on = None

WORKSPACE_TABLES = ("webhook_endpoints", "webhook_deliveries")

GRANTS = """
grant select, insert, update, delete on public.webhook_endpoints to authenticated;
grant select, insert, update, delete on public.webhook_deliveries to authenticated;
revoke all on public.webhook_endpoints from anon;
revoke all on public.webhook_deliveries from anon;
"""

ADMIN = "public.teamos_is_admin(workspace_id)"


def _policy(table: str, name: str, command: str, using, check) -> None:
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
        return
    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} enable row level security")
    op.execute(GRANTS)
    _policy("webhook_endpoints", "webhook_endpoints_admin", "all", ADMIN, ADMIN)
    _policy("webhook_deliveries", "webhook_deliveries_admin", "all", ADMIN, ADMIN)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("drop policy if exists webhook_endpoints_admin on public.webhook_endpoints")
    op.execute("drop policy if exists webhook_deliveries_admin on public.webhook_deliveries")
    for table in WORKSPACE_TABLES:
        op.execute(f"alter table public.{table} disable row level security")
