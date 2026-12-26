from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class GlobalLogout(Base):
    __tablename__ = "global_logouts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    idp_session_id: Mapped[UUID] = mapped_column(ForeignKey("idp_sessions.id", ondelete="CASCADE"), unique=True)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LogoutDelivery(Base):
    __tablename__ = "logout_deliveries"
    __table_args__ = (
        ForeignKeyConstraint(
            ["application_id", "request_id"],
            ["application_login_events.application_id", "application_login_events.request_id"],
            ondelete="CASCADE",
        ),
    )

    logout_id: Mapped[UUID] = mapped_column(ForeignKey("global_logouts.id", ondelete="CASCADE"), primary_key=True)
    application_id: Mapped[UUID] = mapped_column(primary_key=True)
    request_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", server_default="pending")
