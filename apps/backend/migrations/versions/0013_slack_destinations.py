"""Slack as a destination kind on the webhook table.

A Slack channel reuses the delivery machinery instead of duplicating it, so the column says which
shape to post and whether the request is signed. Existing rows are signed, which is what they were.

Revision ID: 0013_slack_destinations
Revises: 0012_webhooks_rls
"""
import sqlalchemy as sa
from alembic import op

revision = "0013_slack_destinations"
down_revision = "0012_webhooks_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "webhook_endpoints",
        sa.Column("kind", sa.String(length=16), nullable=False, server_default="signed"),
    )
    # `secret` stays NOT NULL: a Slack destination stores an empty string rather than inventing a
    # signing secret it would never use. No second DDL is needed, which also keeps this migration
    # portable to SQLite, where ALTER COLUMN is not a statement.


def downgrade() -> None:
    op.drop_column("webhook_endpoints", "kind")
