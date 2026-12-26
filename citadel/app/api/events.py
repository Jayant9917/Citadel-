from datetime import datetime, timezone
from secrets import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.database.connection import get_db, settings
from app.models.application import Application
from app.models.application_login import ApplicationLogin
from app.models.idp_session import IdpSession
from app.models.saml_request import ConsumedSamlRequest
from app.models.user import User
from app.repositories.applications import find_application_by_entity_id

router = APIRouter(prefix="/api/v1/events", tags=["Application activity"])
bearer = HTTPBearer(auto_error=False)


class ApplicationSessionReport(BaseModel):
    entity_id: str = Field(max_length=1024)
    request_id: str = Field(min_length=1, max_length=128)
    user_id: UUID


class LoginActivity(BaseModel):
    application: str
    request_id: str
    received_at: datetime
    logged_out_at: datetime | None


def authenticate_application(
    db: Session, entity_id: str, credential: HTTPAuthorizationCredentials | None
) -> Application:
    expected = settings.CITADEL_APP_EVENT_TOKENS.get(entity_id)
    if not credential or not expected or not expected.get_secret_value() or not compare_digest(
        credential.credentials.encode(), expected.get_secret_value().encode()
    ):
        raise HTTPException(401, "Invalid application credentials.")
    app = find_application_by_entity_id(db, entity_id)
    if app is None or not app.is_active:
        raise HTTPException(403, "Application is not active.")
    return app


@router.post("/login", status_code=204, response_class=Response)
def report_login(
    report: ApplicationSessionReport,
    db: Annotated[Session, Depends(get_db)],
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    app = authenticate_application(db, report.entity_id, credential)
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
    if issued.idp_session_id is not None:
        session = db.scalar(select(IdpSession).where(IdpSession.id == issued.idp_session_id).with_for_update())
        if session is None or session.revoked_at is not None:
            raise HTTPException(409, "The Citadel session has ended.")
    db.add(ApplicationLogin(
        application_id=app.id, request_id=report.request_id, user_id=report.user_id,
        idp_session_id=issued.idp_session_id, received_at=now,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(ApplicationLogin, key)
        if existing is None or existing.user_id != report.user_id:
            raise
    return Response(status_code=204)


@router.post("/logout", status_code=204, response_class=Response)
def report_logout(
    report: ApplicationSessionReport,
    db: Annotated[Session, Depends(get_db)],
    credential: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
):
    app = authenticate_application(db, report.entity_id, credential)
    event = db.get(ApplicationLogin, (app.id, report.request_id))
    if event is None or event.user_id != report.user_id:
        raise HTTPException(409, "No matching reported application sign-in.")
    db.execute(
        update(ApplicationLogin)
        .where(
            ApplicationLogin.application_id == app.id,
            ApplicationLogin.request_id == report.request_id,
            ApplicationLogin.logged_out_at.is_(None),
        )
        .values(logged_out_at=datetime.now(timezone.utc))
    )
    db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=list[LoginActivity])
def my_activity(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    rows = db.execute(
        select(Application.name, ApplicationLogin.request_id, ApplicationLogin.received_at, ApplicationLogin.logged_out_at)
        .join(Application, Application.id == ApplicationLogin.application_id)
        .where(ApplicationLogin.user_id == user.id)
        .order_by(func.coalesce(ApplicationLogin.logged_out_at, ApplicationLogin.received_at).desc(), ApplicationLogin.request_id)
        .limit(20)
    )
    return [
        LoginActivity(application=name, request_id=request_id, received_at=received_at, logged_out_at=logged_out_at)
        for name, request_id, received_at, logged_out_at in rows
    ]
