from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.application_login import ApplicationLogin
from app.models.global_logout import GlobalLogout, LogoutDelivery
from app.models.idp_session import IdpSession


def start_global_logout(db: Session, token_hash: str) -> tuple[UUID, int] | None:
    now = datetime.now(timezone.utc)
    session_id = db.scalar(
        update(IdpSession)
        .where(
            IdpSession.token_hash == token_hash,
            IdpSession.revoked_at.is_(None),
            IdpSession.expires_at > now,
        )
        .values(revoked_at=now)
        .returning(IdpSession.id)
    )
    if session_id is None:
        return None

    operation = GlobalLogout(idp_session_id=session_id, requested_at=now)
    db.add(operation)
    db.flush()
    targets = db.execute(
        select(ApplicationLogin.application_id, ApplicationLogin.request_id)
        .where(
            ApplicationLogin.idp_session_id == session_id,
            ApplicationLogin.logged_out_at.is_(None),
        )
    ).all()
    db.add_all(
        LogoutDelivery(logout_id=operation.id, application_id=app_id, request_id=request_id)
        for app_id, request_id in targets
    )
    logout_id = operation.id
    db.commit()
    return logout_id, len(targets)
