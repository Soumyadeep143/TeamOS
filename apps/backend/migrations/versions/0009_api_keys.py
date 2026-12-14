"""Workspace-owned API keys.

A key belongs to a workspace, not to a person, so a script is never somebody's session. Only a
hash of the secret is stored: the plaintext is shown once at creation and cannot be read back.

Revision ID: 0009_api_keys
Revises: 0008_saved_rls
"""
import sqlalchemy as sa
from alembic import op

revision = "0009_api_keys"
down_revision = "0008_saved_rls"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "api_keys",
        sa.Column("key_id", sa.String(length=64), primary_key=True),
        sa.Column("workspace_id", sa.String(length=64), sa.ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("prefix", sa.String(length=16), nullable=False, index=True),
        sa.Column("secret_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("scopes", sa.String(length=64), nullable=False, server_default="read"),
        sa.Column("created_by", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("last_used_at", sa.DateTime(), nullable=True),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("api_keys")
