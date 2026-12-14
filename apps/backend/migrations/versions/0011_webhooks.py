"""Webhook endpoints and their deliveries.

An endpoint belongs to a workspace, carries its own signing secret and subscribes to named events.
Every attempt is recorded, including the failures, because a webhook that silently stops arriving is
indistinguishable from an integration that was never configured.

Revision ID: 0011_webhooks
Revises: 0010_api_keys_rls
"""
import sqlalchemy as sa
from alembic import op

revision = "0011_webhooks"
down_revision = "0010_api_keys_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "webhook_endpoints",
        sa.Column("endpoint_id", sa.String(length=64), primary_key=True),
        sa.Column("workspace_id", sa.String(length=64), sa.ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("events", sa.String(length=500), nullable=False),
        sa.Column("secret", sa.String(length=80), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "webhook_deliveries",
        sa.Column("delivery_id", sa.String(length=64), primary_key=True),
        sa.Column("endpoint_id", sa.String(length=64), sa.ForeignKey("webhook_endpoints.endpoint_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("workspace_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("event", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("webhook_deliveries")
    op.drop_table("webhook_endpoints")
