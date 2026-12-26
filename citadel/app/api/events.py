from datetime import datetime, timezone
from secrets import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db, settings
from app.models.application import Application
from app.models.application_login import ApplicationLogin
from app.models.saml_request import ConsumedSamlRequest
from app.models.user import User
from app.repositories.applications import find_application_by_entity_id

router = APIRouter(prefix="/api/v1/events", tags=["Application activity"])
bearer = HTTPBearer(auto_error=False)


class LoginReport(BaseModel):
    entity_id: str = Field(max_length=1024)
    request_id: str = Field(min_length=1, max_length=128)
    user_id: UUID


class LoginActivity(BaseModel):
    application: str
    request_id: str
    received_at: datetime


@router.post("/login", status_code=204, response_class=Response)
def report_login(
    report: LoginReport,
    db: Annotated[Session, Depends(get_db)],
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    expected = settings.CITADEL_APP_EVENT_TOKENS.get(report.entity_id)
    if not credential or not expected or not expected.get_secret_value() or not compare_digest(
        credential.credentials.encode(), expected.get_secret_value().encode()
    ):
        raise HTTPException(401, "Invalid application credentials.")
    app = find_application_by_entity_id(db, report.entity_id)
    if app is None or not app.is_active:
        raise HTTPException(403, "Application is not active.")
    key = (app.id, report.request_id)
    existing = db.get(ApplicationLogin, key)
    if existing is not None:
        if existing.user_id != report.user_id:
            raise HTTPException(409, "Login report does not match.")
        return Response(status_code=204)

    now = datetime.now(timezone.utc)
    issued = db.scalar(select(ConsumedSamlRequest).where(
        ConsumedSamlRequest.application_id == app.id,
        ConsumedSamlRequest.request_id == report.request_id,
        ConsumedSamlRequest.user_id == report.user_id,
        ConsumedSamlRequest.expires_at > now,
    ))
    if issued is None:
        raise HTTPException(409, "No matching recent SAML sign-in.")
    db.add(ApplicationLogin(application_id=app.id, request_id=report.request_id, user_id=report.user_id, received_at=now))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(ApplicationLogin, key)
        if existing is None or existing.user_id != report.user_id:
            raise
    return Response(status_code=204)


@router.get("/me", response_model=list[LoginActivity])
def my_activity(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(Application.name, ApplicationLogin.request_id, ApplicationLogin.received_at)
        .join(Application, Application.id == ApplicationLogin.application_id)
        .where(ApplicationLogin.user_id == user.id)
        .order_by(ApplicationLogin.received_at.desc(), ApplicationLogin.request_id)
        .limit(20)
    )
    return [LoginActivity(application=name, request_id=request_id, received_at=received_at) for name, request_id, received_at in rows]
