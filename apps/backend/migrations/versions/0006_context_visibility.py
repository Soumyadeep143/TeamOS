"""Per-resource visibility for shared items.

Default 'workspace': what every existing item is and what a member expects when they share
something with their team. 'private' means the author and workspace admins, nobody else.

The column is NOT NULL with a server default so a reader never has to decide what a missing
value means, and existing rows keep behaving exactly as they did.

Revision ID: 0006_context_visibility
Revises: 0005_comments_row_level_security
"""
import sqlalchemy as sa
from alembic import op

revision = "0006_context_visibility"
down_revision = "0005_comments_row_level_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "contexts",
        sa.Column("visibility", sa.String(length=16), nullable=False, server_default="workspace"),
    )


def downgrade() -> None:
    op.drop_column("contexts", "visibility")
