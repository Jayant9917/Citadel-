"""Create the central login sessions table."""

from alembic import op
import sqlalchemy as sa


revision = "002_create_idp_sessions"
down_revision = "001_create_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "idp_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_idp_sessions_user_id", "idp_sessions", ["user_id"])
    op.create_index("ix_idp_sessions_token_hash", "idp_sessions", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_idp_sessions_token_hash", table_name="idp_sessions")
    op.drop_index("ix_idp_sessions_user_id", table_name="idp_sessions")
    op.drop_table("idp_sessions")
