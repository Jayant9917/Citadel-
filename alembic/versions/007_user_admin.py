"""Add the operator-managed Citadel administrator role."""

import sqlalchemy as sa
from alembic import op

revision = "007_user_admin"
down_revision = "006_global_logout"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade():
    op.drop_column("users", "is_admin")
