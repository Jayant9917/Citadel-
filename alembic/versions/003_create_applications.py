"""Register SAML Service Providers."""

from alembic import op
import sqlalchemy as sa


revision = "003_create_applications"
down_revision = "002_create_idp_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "applications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("entity_id", sa.String(1024), nullable=False, unique=True),
        sa.Column("acs_url", sa.String(2048), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.create_table(
        "consumed_saml_requests",
        sa.Column("application_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.String(128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["application_id"], ["applications.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("application_id", "request_id"),
    )
    op.create_index("ix_consumed_saml_requests_expires_at", "consumed_saml_requests", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_consumed_saml_requests_expires_at", table_name="consumed_saml_requests")
    op.drop_table("consumed_saml_requests")
    op.drop_table("applications")
