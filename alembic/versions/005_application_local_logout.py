"""Track reported local logout for each application sign-in."""

from alembic import op
import sqlalchemy as sa

revision = "005_application_local_logout"
down_revision = "004_application_login_events"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("application_login_events", sa.Column("logged_out_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column("application_login_events", "logged_out_at")
