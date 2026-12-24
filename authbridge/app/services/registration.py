from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import password_hasher
from app.models.user import User
from app.repositories.users import email_exists
from app.schemas.auth import RegisterRequest


class DuplicateEmailError(Exception):
    pass


def register_user(db: Session, data: RegisterRequest) -> None:
    if email_exists(db, data.email):
        raise DuplicateEmailError

    user = User(
        name=data.name,
        email=data.email,
        password_hash=password_hasher.hash(data.password.get_secret_value()),
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # Another request may have registered this email since our first lookup.
        if email_exists(db, data.email):
            raise DuplicateEmailError from None
        raise
