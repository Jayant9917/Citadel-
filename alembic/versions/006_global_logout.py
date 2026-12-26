"""Link application sign-ins to IdP sessions and queue global logout targets."""

from alembic import op
import sqlalchemy as sa

revision = "006_global_logout"
down_revision = "005_application_local_logout"
branch_labels = None
depends_on = None

LINKED_TABLES = ("consumed_saml_requests", "application_login_events")


def upgrade():
    for table in LINKED_TABLES:
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("idp_session_id", sa.Uuid(), nullable=True))
            batch.create_foreign_key(f"fk_{table}_idp_session", "idp_sessions", ["idp_session_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_application_login_events_idp_session_id", "application_login_events", ["idp_session_id"])
    op.create_table(
        "global_logouts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("idp_session_id", sa.Uuid(), sa.ForeignKey("idp_sessions.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "logout_deliveries",
        sa.Column("logout_id", sa.Uuid(), sa.ForeignKey("global_logouts.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("application_id", sa.Uuid(), primary_key=True),
        sa.Column("request_id", sa.String(128), primary_key=True),
        sa.Column("status", sa.String(24), server_default="pending", nullable=False),
        sa.ForeignKeyConstraint(
            ["application_id", "request_id"],
            ["application_login_events.application_id", "application_login_events.request_id"],
            ondelete="CASCADE",
        ),
    )


def downgrade():
    op.drop_table("logout_deliveries")
    op.drop_table("global_logouts")
    op.drop_index("ix_application_login_events_idp_session_id", table_name="application_login_events")
    for table in reversed(LINKED_TABLES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_idp_session", type_="foreignkey")
            batch.drop_column("idp_session_id")
