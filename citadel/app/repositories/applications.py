from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application import Application


def find_application_by_entity_id(db: Session, entity_id: str) -> Application | None:
    return db.scalar(select(Application).where(Application.entity_id == entity_id))
