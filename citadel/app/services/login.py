from datetime import datetime, timezone
from secrets import token_urlsafe

from argon2.exceptions import VerifyMismatchError
from sqlalchemy.orm import Session

from app.core.security import password_hasher
from app.core.session import SESSION_LIFETIME, hash_session_token
from app.models.idp_session import IdpSession
from app.repositories.users import find_by_email
from app.schemas.auth import LoginRequest, LoginResponse


# Spend comparable verification work even when the account doesn't exist.
DUMMY_PASSWORD_HASH = password_hasher.hash(token_urlsafe(32))


class InvalidCredentialsError(Exception):
    pass


def sign_in(db: Session, data: LoginRequest) -> tuple[LoginResponse, str]:
    user = find_by_email(db, data.email)
    password_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    try:
        password_hasher.verify(password_hash, data.password.get_secret_value())
    except VerifyMismatchError:
        raise InvalidCredentialsError from None

    if user is None or not user.is_active:
        raise InvalidCredentialsError

    profile = LoginResponse(name=user.name, email=user.email)
    token = token_urlsafe(32)
    now = datetime.now(timezone.utc)
    db.add(
        IdpSession(
            user_id=user.id,
            token_hash=hash_session_token(token),
            created_at=now,
            expires_at=now + SESSION_LIFETIME,
        )
    )
    db.commit()
    return profile, token
