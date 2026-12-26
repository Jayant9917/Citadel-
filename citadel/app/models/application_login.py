from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class ApplicationLogin(Base):
    __tablename__ = "application_login_events"

    application_id: Mapped[UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    logged_out_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idp_session_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("idp_sessions.id", name="fk_application_login_events_idp_session", ondelete="SET NULL"),
        index=True,
    )
