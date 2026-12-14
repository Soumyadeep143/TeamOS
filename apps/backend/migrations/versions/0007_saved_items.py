"""Saved items, grouped by a label.

A saved item belongs to one member: it is that person's collection, not the workspace's, so the row
carries owner_id and every read filters on it. The label is optional free text, which turns a flat
list into named collections without a second table and a join.

Revision ID: 0007_saved_items
Revises: 0006_context_visibility
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_saved_items"
down_revision = "0006_context_visibility"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "saved_items",
        sa.Column("saved_id", sa.String(length=64), primary_key=True),
        sa.Column("workspace_id", sa.String(length=64), sa.ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("owner_id", sa.String(length=64), nullable=False, index=True),
        sa.Column("context_id", sa.String(length=64), sa.ForeignKey("contexts.context_id", ondelete="CASCADE"), nullable=False),
        sa.Column("label", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("owner_id", "context_id", name="uq_saved_owner_context"),
    )


def downgrade() -> None:
    op.drop_table("saved_items")
