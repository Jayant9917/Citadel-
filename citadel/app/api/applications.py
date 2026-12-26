from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db
from app.models.application import Application

router = APIRouter(prefix="/api/v1/applications", tags=["Applications"])


class RegisteredApplication(BaseModel):
    name: str
    entity_id: str


@router.get("/registered", response_model=list[RegisteredApplication], dependencies=[Depends(get_current_user)])
def registered_applications(db: Annotated[Session, Depends(get_db)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    records = db.execute(
        select(Application.name, Application.entity_id)
        .where(Application.is_active.is_(True))
        .order_by(Application.name, Application.entity_id)
    )
    return [RegisteredApplication(name=name, entity_id=entity_id) for name, entity_id in records]
