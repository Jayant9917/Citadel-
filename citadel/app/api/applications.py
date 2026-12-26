from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_admin
from app.commands.register_application import validate_acs_url
from app.database.connection import get_db
from app.models.application import Application

router = APIRouter(prefix="/api/v1/applications", tags=["Applications"])


class RegisteredApplication(BaseModel):
    name: str
    entity_id: str
    sign_in_url: str | None = None


class NewApplication(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=100)
    entity_id: str = Field(min_length=1, max_length=1024)
    acs_url: str = Field(min_length=1, max_length=2048)

    @field_validator("entity_id")
    @classmethod
    def entity_is_uri(cls, value: str) -> str:
        if not urlsplit(value).scheme or any(char.isspace() or ord(char) < 32 for char in value):
            raise ValueError("Entity ID must be an absolute URI.")
        return value

    @field_validator("acs_url")
    @classmethod
    def validate_callback(cls, value: str) -> str:
        return validate_acs_url(value)


class ManagedApplication(NewApplication):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    is_active: bool


class ApplicationStatus(BaseModel):
    is_active: bool


@router.get("", response_model=list[ManagedApplication], dependencies=[Depends(require_admin)])
def managed_applications(db: Annotated[Session, Depends(get_db)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    return db.scalars(select(Application).order_by(Application.name, Application.entity_id)).all()


@router.post("", status_code=201, response_model=ManagedApplication, dependencies=[Depends(require_admin)])
def create_application(data: NewApplication, db: Annotated[Session, Depends(get_db)]):
    application = Application(**data.model_dump())
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(Application.id).where(Application.entity_id == data.entity_id)) is not None:
            raise HTTPException(409, "That Entity ID is already registered.") from None
        raise
    db.refresh(application)
    return application


@router.get("/{application_id:uuid}", response_model=ManagedApplication, dependencies=[Depends(require_admin)])
def managed_application(application_id: UUID, db: Annotated[Session, Depends(get_db)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(404, "Application not found.")
    return application


@router.patch("/{application_id:uuid}", response_model=ManagedApplication, dependencies=[Depends(require_admin)])
def change_application_status(application_id: UUID, data: ApplicationStatus, db: Annotated[Session, Depends(get_db)]):
    application = db.get(Application, application_id)
    if application is None:
        raise HTTPException(404, "Application not found.")
    application.is_active = data.is_active
    db.commit()
    db.refresh(application)
    return application


def demo_sign_in_url(entity_id: str, acs_url: str) -> str | None:
    # The bundled demo profiles share a fixed ACS and SAML start route.
    if entity_id not in {"urn:citadel:app-c", "urn:citadel:app-d"}:
        return None
    try:
        url = urlsplit(acs_url)
        port = url.port
    except ValueError:
        return None
    if (
        url.scheme == "http"
        and port
        and url.netloc == f"localhost:{port}"
        and url.path == "/api/iam/callback"
        and not url.query
        and not url.fragment
    ):
        return f"http://localhost:{port}/api/iam/login"
    return None


@router.get("/registered", response_model=list[RegisteredApplication], dependencies=[Depends(get_current_user)])
def registered_applications(db: Annotated[Session, Depends(get_db)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    records = db.execute(
        select(Application.name, Application.entity_id, Application.acs_url)
        .where(Application.is_active.is_(True))
        .order_by(Application.name, Application.entity_id)
    )
    return [
        RegisteredApplication(name=name, entity_id=entity_id, sign_in_url=demo_sign_in_url(entity_id, acs_url))
        for name, entity_id, acs_url in records
    ]
