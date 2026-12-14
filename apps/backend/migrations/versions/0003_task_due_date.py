"""Task due dates.

A due date is a plain ISO date (YYYY-MM-DD), not a timestamp: "due Thursday" means the
whole of Thursday in the reader's own timezone, and a timestamp would silently pick one.
Null means no date was set, which is different from "due now".

Revision ID: 0003_task_due_date
Revises: 0002_row_level_security
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_task_due_date"
down_revision = "0002_row_level_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("due_date", sa.String(length=10), nullable=True))


def downgrade() -> None:
    op.drop_column("tasks", "due_date")
