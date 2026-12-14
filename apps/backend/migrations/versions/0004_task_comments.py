"""Comments on tasks.

A comment stores its workspace id as well as its task id: the workspace id is what the
authorisation layer filters on, and a comment without one would need a join to be
authorised, which is exactly where a scoping bug hides.

Revision ID: 0004_task_comments
Revises: 0003_task_due_date
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_task_comments"
down_revision = "0003_task_due_date"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "comments",
        sa.Column("comment_id", sa.String(length=64), primary_key=True),
        sa.Column("workspace_id", sa.String(length=64), sa.ForeignKey("workspaces.workspace_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("task_id", sa.String(length=64), sa.ForeignKey("tasks.task_id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("author_id", sa.String(length=64), nullable=False),
        sa.Column("body", sa.String(length=2000), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("comments")
