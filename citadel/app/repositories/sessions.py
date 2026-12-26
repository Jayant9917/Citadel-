from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.idp_session import IdpSession
from app.models.user import User


def find_active_session_user(db: Session, token_hash: str) -> User | None:
    result = find_active_session(db, token_hash)
    return result[0] if result is not None else None


def find_active_session(db: Session, token_hash: str) -> tuple[User, IdpSession] | None:
    result = db.execute(
        select(User, IdpSession)
        .join(IdpSession, IdpSession.user_id == User.id)
        .where(
            IdpSession.token_hash == token_hash,
            IdpSession.revoked_at.is_(None),
            IdpSession.expires_at > datetime.now(timezone.utc),
            User.is_active.is_(True),
        )
    ).one_or_none()
    return (result.User, result.IdpSession) if result is not None else None


def revoke_session(db: Session, token_hash: str) -> None:
    db.execute(
        update(IdpSession)
        .where(IdpSession.token_hash == token_hash, IdpSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(timezone.utc))
    )
