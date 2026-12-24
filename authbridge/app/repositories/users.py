from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


def email_exists(db: Session, email: str) -> bool:
    return db.scalar(select(User.id).where(User.email == email)) is not None


def find_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))
