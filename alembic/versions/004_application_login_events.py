"""Store acknowledged application sign-ins."""

from alembic import op
import sqlalchemy as sa

revision = "004_application_login_events"
down_revision = "003_create_applications"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("consumed_saml_requests") as batch:
        batch.add_column(sa.Column("user_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_consumed_saml_requests_user", "users", ["user_id"], ["id"], ondelete="CASCADE")
    op.create_table(
        "application_login_events",
        sa.Column("application_id", sa.Uuid(), sa.ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("request_id", sa.String(128), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_application_login_events_user_id", "application_login_events", ["user_id"])


def downgrade():
    op.drop_table("application_login_events")
    with op.batch_alter_table("consumed_saml_requests") as batch:
        batch.drop_constraint("fk_consumed_saml_requests_user", type_="foreignkey")
        batch.drop_column("user_id")
